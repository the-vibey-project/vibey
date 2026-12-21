# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
from dataclasses import fields
from pathlib import Path
from typing import Any

from vibey.domain.codexloop.models.plan_windows import PlanWindows
from vibey.domain.codexloop.models.rate_limit_window import RateLimitWindow
from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.infrastructure.codexloop.models.agent_script import AgentScript
from vibey.infrastructure.codexloop.models.scripted_turn import ScriptedTurn
from vibey.infrastructure.codexloop.services.interfaces.scripted_support_interface import (
    ScriptedSupportInterface,
)
from vibey.infrastructure.codexloop.services.scripted_agent_gateway import ScriptedAgentGateway
from vibey.infrastructure.codexloop.services.scripted_capacity_probe import ScriptedCapacityProbe


class ScriptedSupport(ScriptedSupportInterface):
    """JSON-scripted AgentGateway / CapacityProbe for system-live tests.

    Activated only via the composition-root test gate in ``bootstrap`` when both
    ``CODEXLOOP_ALLOW_TEST_AGENT=1`` and ``CODEXLOOP_TEST_AGENT_SCRIPT`` are set.
    Not a user-facing feature.
    """

    ALLOW_TEST_AGENT_ENV = "CODEXLOOP_ALLOW_TEST_AGENT"

    TEST_AGENT_SCRIPT_ENV = "CODEXLOOP_TEST_AGENT_SCRIPT"

    @staticmethod
    def load_agent_script(path: Path | str) -> AgentScript:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("agent script root must be a JSON object")
        probes_raw = raw.get("probes", [{}])
        turns_raw = raw.get("turns", [])
        if not isinstance(probes_raw, list) or not isinstance(turns_raw, list):
            raise ValueError("agent script 'probes' and 'turns' must be arrays")
        if not turns_raw:
            raise ValueError("agent script must include at least one turn")
        probes = tuple(ScriptedSupport._parse_signals(item) for item in probes_raw)
        turns = tuple(ScriptedSupport._parse_turn(item) for item in turns_raw)
        return AgentScript(probes=probes, turns=turns)

    @staticmethod
    def resolve_test_agent_from_env() -> tuple[ScriptedAgentGateway, ScriptedCapacityProbe] | None:
        """Return scripted adapters when the test gate is fully enabled.

        Raises ``RuntimeError`` if the script path is set without the allow flag.
        """
        allow = os.environ.get(ScriptedSupport.ALLOW_TEST_AGENT_ENV, "").strip()
        script_path = os.environ.get(ScriptedSupport.TEST_AGENT_SCRIPT_ENV, "").strip()
        if script_path and allow not in {"1", "true", "TRUE", "yes", "YES"}:
            raise RuntimeError(
                f"{ScriptedSupport.TEST_AGENT_SCRIPT_ENV} is set but {ScriptedSupport.ALLOW_TEST_AGENT_ENV}=1 is "
                "required. The scripted agent is test-only and will not activate "
                "without the allow flag."
            )
        if not script_path:
            return None
        if allow not in {"1", "true", "TRUE", "yes", "YES"}:  # pragma: no cover — raised above
            return None
        script = ScriptedSupport.load_agent_script(script_path)
        return ScriptedAgentGateway(script.turns), ScriptedCapacityProbe(script.probes)

    @staticmethod
    def _parse_turn(item: object) -> ScriptedTurn:
        if not isinstance(item, dict):
            raise ValueError("each turn must be a JSON object")
        signals = ScriptedSupport._parse_signals(item.get("signals", {}))
        thread_id = item.get("thread_id", "scripted-session")
        return ScriptedTurn(
            signals=signals,
            thread_id=None if thread_id is None else str(thread_id),
            cost_dollars=float(item.get("cost_dollars", 0.0)),
        )

    @staticmethod
    def _parse_signals(item: object) -> TurnSignals:
        if isinstance(item, dict) and "signals" in item and set(item) <= {"signals"}:
            item = item["signals"]
        if not isinstance(item, dict):
            raise ValueError("signals must be a JSON object")
        data: dict[str, Any] = dict(item)
        if "plan_windows" in data:
            data["plan_windows"] = ScriptedSupport._parse_plan_windows(data["plan_windows"])
        known = {f.name for f in fields(TurnSignals)}
        filtered = {k: v for k, v in data.items() if k in known}
        return TurnSignals(**filtered)

    @staticmethod
    def _parse_plan_windows(raw: object) -> PlanWindows | None:
        if raw is None:
            return None
        if not isinstance(raw, dict):
            raise ValueError("plan_windows must be an object")
        return PlanWindows(
            primary=ScriptedSupport._parse_window(raw.get("primary")),
            secondary=ScriptedSupport._parse_window(raw.get("secondary")),
            plan_type=None if raw.get("plan_type") is None else str(raw["plan_type"]),
            limit_reached=(
                None
                if raw.get("rate_limit_reached_type") is None
                else str(raw["rate_limit_reached_type"])
            ),
        )

    @staticmethod
    def _parse_window(raw: object) -> RateLimitWindow | None:
        if raw is None:
            return None
        if not isinstance(raw, dict):
            return None
        minutes = raw.get("window_minutes")
        if not isinstance(minutes, int):
            return None
        used = raw.get("used_percent")
        return RateLimitWindow(
            used_percent=float(used) if isinstance(used, int | float) else None,
            window_minutes=minutes,
            resets_at=None,
        )
