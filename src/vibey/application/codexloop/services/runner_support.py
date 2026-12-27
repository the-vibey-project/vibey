# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from typing import assert_never

from vibey.application.codexloop.contracts.turn_outcome import TurnOutcome
from vibey.application.codexloop.models.permission_mode import PermissionMode
from vibey.application.codexloop.services.interfaces.runner_support_interface import (
    RunnerSupportInterface,
)
from vibey.domain.codexloop.models.available import Available
from vibey.domain.codexloop.models.blocked import Blocked
from vibey.domain.codexloop.models.continue_model import ContinueModel
from vibey.domain.codexloop.models.error_class import ErrorClass
from vibey.domain.codexloop.models.sandbox_mode import SandboxMode
from vibey.domain.codexloop.models.turn_signals import TurnSignals
from vibey.domain.codexloop.services.classify import Classify
from vibey.domain.codexloop.services.codexloop_capacity import CodexloopCapacity
from vibey.domain.codexloop.services.codexloop_completion import CodexloopCompletion
from vibey.domain.codexloop.services.completion_evaluator import CompletionEvaluator
from vibey.domain.codexloop.services.error_codes import ErrorCodes


class RunnerSupport(RunnerSupportInterface):
    """AutonomousRunner — executes domain.loop Decisions against application ports."""

    _FAR_FUTURE = timedelta(days=3650)

    _ZERO = timedelta(0)

    @staticmethod
    def _discard_artifact(name: str, content: str) -> None:
        del name, content

    @staticmethod
    def _permission_mode(sandbox: SandboxMode) -> PermissionMode:
        match sandbox:
            case SandboxMode.READ_ONLY:
                return PermissionMode.READ_ONLY
            case SandboxMode.DANGER_FULL_ACCESS:
                return PermissionMode.FULL_ACCESS
            case SandboxMode.WORKSPACE_WRITE:
                return PermissionMode.AUTONOMOUS
            case _:  # pragma: no cover — exhaustive StrEnum
                assert_never(sandbox)

    @staticmethod
    def _continuation(remaining: Sequence[str]) -> str:
        if remaining:
            items = "\n".join(f"- {name}" for name in remaining)
            body = f"Continue. Remaining work:\n{items}"
        else:
            body = "Continue."
        return RunnerSupport._voiced(
            f"{body}\n\n"
            "When the entire task is fully complete, output "
            f"{CodexloopCompletion.DEFAULT_DONE_MARKER} on its own line."
        )

    @staticmethod
    def _voiced(prompt: str) -> str:
        # Module-level because the state machine needs the same pure prompt transform for its
        # first and later turns; there is no I/O or substitution seam (ADR-0016 last resort).
        return (
            "Voice contract (mandatory, with no exceptions): in every response, refer to "
            "yourself only as I/me/my/mine/myself; address the operator only as "
            "you/your/yours/yourself; never call yourself the agent, assistant, model, or "
            "another third-person label. Use we/us/our/ours/ourselves only in direct speech "
            "to the operator when explicitly meaning yourself and the operator together, never "
            "for yourself alone or in self-talk. "
            "The same rule governs your hidden thinking and reasoning channel: it is "
            "model-authored self-talk, not direct speech to the operator, so it never uses we, "
            f"us, our, ours, or ourselves.\n\n{prompt}"
        )

    @staticmethod
    def _interpret(
        turn: TurnOutcome, evaluator: CompletionEvaluator
    ) -> tuple[CodexloopCapacity.CapacityState, CodexloopCompletion.CompletionVerdict]:
        if turn.signals is None:
            return Available(), ContinueModel(remaining=[])
        capacity = Classify.classify(turn.signals)
        completion = evaluator.evaluate(turn.signals, capacity)
        if isinstance(capacity, Available) and RunnerSupport._is_fatal_turn(turn.signals):
            reason = (
                turn.signals.error_code
                or turn.signals.error_type
                or ("turn_failed" if turn.signals.failed else "fatal")
            )
            return capacity, Blocked(reason=reason)
        return capacity, completion

    @staticmethod
    def _is_fatal_turn(signals: TurnSignals) -> bool:
        if ErrorCodes.classify_code(signals.error_code, None) is ErrorClass.FATAL:
            return True
        if ErrorCodes.classify_code(None, signals.error_type) is ErrorClass.FATAL:
            return True
        return signals.failed

    @staticmethod
    def _int_field(value: object) -> int:
        if isinstance(value, int):
            return value
        return 0

    @staticmethod
    def _float_field(value: object) -> float:
        if isinstance(value, int | float):
            return float(value)
        return 0.0
