# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.gate_mode import GateMode
from vibey.domain.engine.models.gate_result import GateResult
from vibey.domain.engine.models.gate_rule import GateRule
from vibey.domain.engine.models.violation import Violation
from vibey.domain.engine.services.driver_brief import DriverBrief
from vibey.domain.engine.services.interfaces.driver_gate_interface import DriverGateInterface


class DriverGate(DriverGateInterface):
    """Verifies a driver brief. Pure: the caller supplies the digest it read now."""

    RULES: tuple[GateRule, ...] = (
        GateRule.R1_REMAINING,
        GateRule.R6_RANGE,
        GateRule.R7_ARTIFACTS,
        GateRule.R10_CONTAINMENT,
    )

    def verify(
        self,
        brief: DriverBrief,
        *,
        digest_now: str | None,
        mode: GateMode,
        attempts: int,
    ) -> GateResult:
        violations: list[Violation] = []
        if not brief.next_action.strip():
            violations.append(Violation(GateRule.R1_REMAINING, None, "no next action"))
        if mode is GateMode.FULL_TRANSCRIPT and not brief.transcript_copy:
            violations.append(
                Violation(GateRule.R6_RANGE, None, "full-transcript mode names no copy")
            )
        if digest_now is None:
            violations.append(Violation(GateRule.R6_RANGE, None, "transcript unreadable"))
        elif digest_now != brief.transcript_digest:
            violations.append(
                Violation(GateRule.R6_RANGE, None, "transcript changed after the brief")
            )
        if not brief.head_sha:
            violations.append(Violation(GateRule.R7_ARTIFACTS, None, "no repository head"))
        if not brief.session_id or not brief.cwd.startswith("/"):
            violations.append(
                Violation(GateRule.R10_CONTAINMENT, None, "no session id or relative cwd")
            )
        return GateResult(
            ok=not violations,
            mode=mode,
            attempts=attempts,
            violations=tuple(violations),
            rules_run=self.RULES,
        )
