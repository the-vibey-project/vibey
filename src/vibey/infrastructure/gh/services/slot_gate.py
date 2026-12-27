# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from vibey.infrastructure.gh.services.device_fingerprint import DeviceFingerprint
from vibey.infrastructure.gh.services.interfaces.slot_gate_interface import SlotGateInterface
from vibey.infrastructure.gh.services.interfaces.slot_verdict_interface import SlotVerdictInterface
from vibey.infrastructure.gh.services.slot_decision import SlotDecision
from vibey.infrastructure.gh.services.slots import Slots


class SlotGate(SlotGateInterface):
    """The declared value, checked against this device's evidence (8.j, 12.c).

    - `1` is always allowed: it is 8.c's floor and needs no evidence.
    - `"measured"` takes the ideal N the evidence supports, re-judged against the bounds
      declared now; no evidence, or evidence for another device, means one.
    - A number above one is refused -- one runs instead, and the refusal names what is
      missing -- unless the evidence for this device measured that number inside every
      bound and faster than one. "By measurement" is a gate, not a judgement.
    """

    def __init__(
        self,
        verdict: SlotVerdictInterface,
        *,
        max_age_days: float,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._verdict = verdict
        self._max_age_days = max_age_days
        self._now = now

    def problem(self, fingerprint: DeviceFingerprint, evidence: Mapping[str, Any] | None) -> str:
        if evidence is None:
            return f"no calibration evidence for this device (fingerprint {fingerprint.key()})"
        if (
            evidence.get("schema") != Slots.EVIDENCE_SCHEMA
            or not evidence.get("steps")
            or evidence.get("contaminated")
        ):
            return "the evidence for this device is not a complete, clean calibration"
        changed = fingerprint.differences(evidence.get("fingerprint", {}))
        if changed:
            return "the evidence is stale: " + "; ".join(changed)
        try:
            ended = datetime.fromisoformat(str(evidence.get("cutoff", {}).get("ended")))
        except ValueError:
            return "the evidence does not say when it was measured"
        age = (self._now() - ended).total_seconds() / 86400
        if age > self._max_age_days:
            return (
                f"the evidence is stale: measured {age:.0f} days ago, beyond {self._max_age_days:g}"
            )
        return ""

    def decide(self, declared: int | str, fingerprint: Any, evidence: Any) -> SlotDecision:
        if declared == 1:
            return SlotDecision(1, "[local_models] concurrent_runs = 1: one run at a time (8.c)")
        if fingerprint is None or fingerprint.missing:
            unread = ", ".join(fingerprint.missing) if fingerprint is not None else "everything"
            return SlotDecision(
                1,
                f"this device could not be fingerprinted ({unread} unread), so no evidence can be"
                " matched to it; one run at a time",
                refused=declared != Slots.MEASURED,
            )
        problem = self.problem(fingerprint, evidence)
        if problem:
            if declared == Slots.MEASURED:
                return SlotDecision(
                    1, f"{problem}; unmeasured or stale means one", recalibrate=True
                )
            return SlotDecision(
                1,
                f"concurrent_runs = {declared} refused: {problem}. Run `vibey-gh slots calibrate`"
                " on this device",
                recalibrate=True,
                refused=True,
            )
        judgement = self._verdict.judge(evidence)
        when = evidence["cutoff"]["ended"][:10]
        if declared == Slots.MEASURED:
            return SlotDecision(
                judgement["ideal"],
                f"measured on this device on {when}: {judgement['ideal']} concurrent run(s)"
                " reach the best throughput inside every bound",
            )
        steps = {step["parallel"]: step for step in judgement["steps"]}
        step = steps.get(declared) if isinstance(declared, int) else None
        one = steps.get(1, {}).get("throughput_turns_per_hour", 0.0)
        if step is None:
            reason = f"{declared} was never measured on this device (measured: {sorted(steps)})"
        elif not step["within_bounds"]:
            reason = f"{declared} broke a bound on this device: {step['breaches'][0]}"
        elif step["throughput_turns_per_hour"] < one * (
            1 + self._verdict.bounds.min_throughput_gain
        ):
            reason = f"{declared} measured no significant gain over one on this device"
        else:
            return SlotDecision(
                step["parallel"], f"{declared}: measured inside every bound on {when}"
            )
        return SlotDecision(1, f"concurrent_runs = {declared} refused: {reason}", refused=True)
