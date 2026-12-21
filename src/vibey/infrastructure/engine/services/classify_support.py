# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.engine_capacity import EngineCapacity
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.failure_class import FailureClass
from vibey.domain.engine.models.window_exhausted import WindowExhausted
from vibey.domain.engine.services.engine import Engine
from vibey.infrastructure.engine.services.interfaces.classify_support_interface import (
    ClassifySupportInterface,
)


class ClassifySupport(ClassifySupportInterface):
    """Vendor error -> vibey's CapacityState, and exit code + tail -> FailureClass
    (rotation-and-engines.md §6.2-6.3).

    The runners emit the *loop family's shared CapacityState shape in
    spirit (domain/capacity.py's docstring: "inherited from the *loop family,
    unchanged in spirit"), but each vendor's own error payload -- what actually
    comes back from the provider before the runner normalizes it -- has a
    different shape. Most per-engine parsers below still encode a plausible,
    clearly-documented shape per vendor rather than a captured payload, because
    no live accounts were available for them; they are the seam a real
    captured-payload fixture would replace without touching anything above
    classify_capacity's call site.

    What is load-bearing and *is* tested exhaustively here: credits and window
    exhaustion are never confused, regardless of which engine's payload shape
    produced the classification -- that is the one rule the whole `*loop`
    family exists to protect (domain/circuit.py's property test enforces the
    downstream half; this module is the upstream half).
    """

    _WORK_MARKERS = (
        "FAILED ",
        "AssertionError",
        "assert ",
        "pytest",
        "Test failed",
        "compile error",
        "SyntaxError",
    )

    _ENGINE_MARKERS = (
        "Traceback (most recent call last)",
        "panic:",
        "Segmentation fault",
        "core dumped",
        "unexpected EOF",
        "runner crashed",
    )

    _VIBEY_MARKERS = ("VibeyInternalError",)

    _CLAUDELOOP_CAPACITY_NAMES = {
        "CreditsExhausted": "credits_exhausted",
        "WindowExhausted": "window_exhausted",
        "AuthenticationFailed": "auth_failed",
        "BackendMisconfigured": "backend_misconfigured",
        "Available": "available",
    }

    @staticmethod
    def _classify_claudeloop(raw: Mapping[str, object]) -> EngineCapacity.CapacityState:
        """claudeloop and claudeloop-local: one binary, one error vocabulary.

        `BackendMisconfigured` -- a local backend that is unreachable, a model not pulled
        or failing to load, a context window too small (claudeloop exits 78 for it) -- is
        read as AuthenticationFailed: the one terminal, non-waitable state, the same one
        qwenloop's `configuration_error` maps to. Waiting cannot fix a configuration, and
        it must never become CreditsExhausted, which it is not.
        """
        capacity = raw.get("capacity")
        if isinstance(capacity, str):
            state_name = ClassifySupport._CLAUDELOOP_CAPACITY_NAMES.get(capacity)
            capacity = {} if state_name is None else {"state": state_name}
        if not isinstance(capacity, Mapping):
            return Available()
        state = capacity.get("state")
        if state == "backend_misconfigured":
            reason = str(capacity.get("reason", "") or "")
            detail = str(capacity.get("detail", "") or "")
            return AuthenticationFailed(
                detail=": ".join(part for part in ("backend misconfigured", reason, detail) if part)
            )
        if state == "credits_exhausted":
            return CreditsExhausted(can_purchase=bool(capacity.get("can_purchase", True)))
        if state == "window_exhausted":
            resets_at = capacity.get("resets_at")
            return WindowExhausted(
                resets_at=ClassifySupport._parse_dt(resets_at),
                rate_limit_type=capacity.get("rate_limit_type"),
            )
        if state == "auth_failed":
            return AuthenticationFailed(detail=str(capacity.get("detail", "")))
        return Available()

    @staticmethod
    def _classify_codexloop(raw: Mapping[str, object]) -> EngineCapacity.CapacityState:
        error = raw.get("error")
        if not isinstance(error, Mapping):
            return Available()
        code = error.get("code")
        if code == "insufficient_quota":
            return CreditsExhausted(can_purchase=True)
        if code == "rate_limit_exceeded":
            return WindowExhausted(
                resets_at=ClassifySupport._parse_dt(error.get("reset_at")), rate_limit_type="rpm"
            )
        if code in ("invalid_api_key", "unauthorized", "forbidden"):
            return AuthenticationFailed(detail=str(error.get("message", "")))
        return Available()

    @staticmethod
    def _classify_qwenloop(raw: Mapping[str, object]) -> EngineCapacity.CapacityState:
        """Normalize qwenloop's local lifecycle states.

        The credits shape exists only for shared conformance testing; qwenloop's
        runtime never emits it for a local resource or configuration failure.
        """
        state = raw.get("local_state")
        if state == "credits_exhausted":
            return CreditsExhausted(can_purchase=False)
        if state == "busy":
            return WindowExhausted(
                resets_at=ClassifySupport._parse_dt(raw.get("retry_at")), rate_limit_type="local"
            )
        if state == "configuration_error":
            return AuthenticationFailed(detail=str(raw.get("detail", "")))
        return Available()

    _CLASSIFIERS = {
        EngineId.CLAUDELOOP: _classify_claudeloop,
        EngineId.CODEXLOOP: _classify_codexloop,
        # The same runner, so the same lifecycle states (ADR-0064).
        EngineId.GPTOSSLOOP: _classify_qwenloop,
        EngineId.QWENLOOP: _classify_qwenloop,
        EngineId.CLAUDELOOP_LOCAL: _classify_claudeloop,
    }

    @staticmethod
    def classify_capacity(
        engine_id: EngineId, raw: Mapping[str, object]
    ) -> EngineCapacity.CapacityState:
        return ClassifySupport._CLASSIFIERS[engine_id](raw)

    CREDITS_FIXTURES: dict[EngineId, dict[str, object]] = {
        EngineId.CLAUDELOOP: {"capacity": {"state": "credits_exhausted", "can_purchase": True}},
        EngineId.CODEXLOOP: {"error": {"code": "insufficient_quota", "message": "quota exceeded"}},
        EngineId.GPTOSSLOOP: {"local_state": "credits_exhausted"},
        EngineId.QWENLOOP: {"local_state": "credits_exhausted"},
        # The class-name shape claudeloop really writes; claudeloop-local's runtime
        # never emits it, like qwenloop's, but the shared conformance check does.
        EngineId.CLAUDELOOP_LOCAL: {"capacity": "CreditsExhausted"},
    }

    WINDOW_FIXTURES: dict[EngineId, dict[str, object]] = {
        EngineId.CLAUDELOOP: {
            "capacity": {
                "state": "window_exhausted",
                "resets_at": "2026-01-01T00:05:00+00:00",
                "rate_limit_type": "rpm",
            }
        },
        EngineId.CODEXLOOP: {
            "error": {"code": "rate_limit_exceeded", "reset_at": "2026-01-01T00:05:00+00:00"}
        },
        EngineId.GPTOSSLOOP: {"local_state": "busy", "retry_at": "2026-01-01T00:05:00+00:00"},
        EngineId.QWENLOOP: {"local_state": "busy", "retry_at": "2026-01-01T00:05:00+00:00"},
        # A local server answering 503 (busy loading a model): claudeloop waits on it.
        EngineId.CLAUDELOOP_LOCAL: {
            "capacity": {
                "state": "window_exhausted",
                "resets_at": "2026-01-01T00:05:00+00:00",
                "rate_limit_type": "local",
            }
        },
    }

    AUTH_FIXTURES: dict[EngineId, dict[str, object]] = {
        EngineId.CLAUDELOOP: {"capacity": {"state": "auth_failed", "detail": "expired key"}},
        EngineId.CODEXLOOP: {"error": {"code": "invalid_api_key", "message": "bad key"}},
        EngineId.GPTOSSLOOP: {"local_state": "configuration_error", "detail": "model missing"},
        EngineId.QWENLOOP: {"local_state": "configuration_error", "detail": "model missing"},
        EngineId.CLAUDELOOP_LOCAL: {"capacity": "BackendMisconfigured"},
    }

    AVAILABLE_FIXTURES: dict[EngineId, dict[str, object]] = {
        EngineId.CLAUDELOOP: {},
        EngineId.CODEXLOOP: {},
        EngineId.GPTOSSLOOP: {"local_state": "available"},
        EngineId.QWENLOOP: {"local_state": "available"},
        EngineId.CLAUDELOOP_LOCAL: {"capacity": "Available"},
    }

    @staticmethod
    def _parse_dt(value: object) -> datetime | None:
        if not isinstance(value, str):
            return None
        return datetime.fromisoformat(value)

    @staticmethod
    def attribute_failure(exit_code: int, tail: str) -> FailureClass:
        """Attribution order matters: a WORK-class signal (the project's own
        test suite failing) must win even if the tail also contains an
        incidental traceback, because a failing pytest must never open the
        engine's circuit."""
        if any(marker in tail for marker in ClassifySupport._WORK_MARKERS):
            return FailureClass.WORK
        if any(marker in tail for marker in ClassifySupport._VIBEY_MARKERS):
            return FailureClass.VIBEY
        if exit_code == 0:
            return FailureClass.WORK
        # A backend the runner itself declared misconfigured (exit 78) is the engine's
        # configuration, not the project's code: ENGINE, below the WORK markers so a
        # failing test suite in the same tail still reads as the work's fault.
        engine_exits = (124, 137, -9, Engine.EXIT_CODE_BACKEND_MISCONFIGURED)
        if (
            any(marker in tail for marker in ClassifySupport._ENGINE_MARKERS)
            or exit_code in engine_exits
        ):
            return FailureClass.ENGINE
        return FailureClass.WORK
