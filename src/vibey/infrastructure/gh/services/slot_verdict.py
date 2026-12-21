# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.slot_verdict_interface import SlotVerdictInterface
from vibey.infrastructure.gh.services.slot_bounds import SlotBounds
from vibey.infrastructure.gh.services.slots import Slots


class SlotVerdict(SlotVerdictInterface):
    """The bounds, applied. Pure: the same evidence and bounds always give the same answer,
    which is what lets the gate re-judge old evidence against today's declaration."""

    def __init__(self, bounds: SlotBounds) -> None:
        self.bounds = bounds

    def pressure(
        self, step: Mapping[str, Any], first: Mapping[str, Any], memory_bytes: int
    ) -> list[str]:
        """The memory bounds: wired over the ceiling, and swap-outs rising.

        At one slot these are reported, never refusing: one run at a time is 8.c's floor and
        the reference every other step is measured against, so a machine that already
        strains at one learns that loudly, and still runs one.
        """
        b = self.bounds
        memory = step.get("memory", {})
        found: list[str] = []
        ceiling = b.wired_ceiling_fraction * memory_bytes
        peak = int(memory.get("wired_peak_bytes", 0) or 0)
        if memory_bytes and peak > ceiling:
            found.append(
                f"wired memory peaked at {peak / Slots.GB:.2f} GB, over the {ceiling / Slots.GB:.2f} GB ceiling"
            )
        base_rate = float(first.get("memory", {}).get("swapout_mb_per_minute", 0.0) or 0.0)
        allowance = (
            b.swap_floor_mb_per_minute
            if step is first
            else max(base_rate * b.swap_growth_factor, b.swap_floor_mb_per_minute)
        )
        rate = float(memory.get("swapout_mb_per_minute", 0.0) or 0.0)
        if rate > allowance:
            found.append(
                f"swap-outs ran at {rate} MB/min, over the {round(allowance, 2)} MB/min allowance"
            )
        return found

    def breaches(
        self,
        step: Mapping[str, Any],
        first: Mapping[str, Any],
        memory_bytes: int,
        baseline_fidelity: float,
    ) -> list[str]:
        b = self.bounds
        memory = step.get("memory", {})
        server = step.get("server", {})
        found: list[str] = []
        if not memory.get("readable"):
            found.append("the host's memory could not be read, so the wired bound is unmeasured")
        if step is not first:
            found.extend(self.pressure(step, first, memory_bytes))
            fit_first = {o["turn_id"] for o in first.get("outcomes", []) if not o["error"]}
            lost = [
                o["turn_id"]
                for o in step.get("outcomes", [])
                if o["error"] and o["turn_id"] in fit_first
            ]
            if lost:
                found.append(
                    f"{len(lost)} turn(s) that ran at one slot failed here: {', '.join(lost[:5])}"
                )
            fidelity = step.get("fidelity", {}).get("structural")
            floor = baseline_fidelity - b.fidelity_tolerance
            if fidelity is None or fidelity < floor:
                found.append(f"structural fidelity {fidelity} is below {round(floor, 4)}")
        odd = {
            reason: n
            for reason, n in step.get("done_reasons", {}).items()
            if reason not in ("stop", "length")
        }
        if odd:
            found.append(f"answers ended for reasons other than stop or length: {odd}")
        for key, words in (
            ("truncations_during", "truncation"),
            ("shifts_during", "context shift"),
            ("device_failures_during", "device failure"),
        ):
            if server.get(key):
                found.append(f"the runner logged {server[key]} {words} line(s) during the step")
        calibration = memory.get("residency", {}).get("calibration", {})
        if server.get("loads_during") or calibration.get("changes"):
            found.append(
                f"the model was loaded or evicted during the step ({server.get('loads_during', 0)}"
                f" load(s), {calibration.get('changes', 0)} residency change(s))"
            )
        foreign = memory.get("residency", {}).get("production", {}).get("models")
        if foreign:
            found.append(
                f"another runner held {foreign} resident during the step; the reading is contaminated"
            )
        return found

    def judge(self, evidence: Mapping[str, Any]) -> dict[str, Any]:
        steps = sorted(evidence.get("steps", []), key=lambda step: step["parallel"])
        memory_bytes = int(evidence.get("fingerprint", {}).get("memory_bytes", 0) or 0)
        baseline_fidelity = float(evidence.get("self_consistency", {}).get("structural") or 1.0)
        judged: list[dict[str, Any]] = []
        best = 0.0
        flat = 0
        stop = ""
        for step in steps:
            found = self.breaches(step, steps[0], memory_bytes, baseline_fidelity)
            warnings = self.pressure(step, steps[0], memory_bytes) if step is steps[0] else []
            throughput = float(step.get("throughput_turns_per_hour", 0.0))
            improves = not found and throughput >= best * (1 + self.bounds.min_throughput_gain)
            judged.append(
                {
                    "parallel": step["parallel"],
                    "within_bounds": not found,
                    "breaches": found,
                    "floor_warnings": warnings,
                    "throughput_turns_per_hour": throughput,
                    "improves": improves,
                }
            )
            if found:
                stop = f"a bound broke at {step['parallel']}: {found[0]}"
                break
            flat = 0 if improves else flat + 1
            best = max(best, throughput)
            if flat >= 2:
                stop = (
                    f"throughput stopped improving: {flat} steps without a"
                    f" {self.bounds.min_throughput_gain:.0%} gain"
                )
                break
        inside = [j for j in judged if j["within_bounds"]]
        top = max((j["throughput_turns_per_hour"] for j in inside), default=0.0)
        gain = 1 + self.bounds.min_throughput_gain
        ideal = min(
            (j["parallel"] for j in inside if j["throughput_turns_per_hour"] * gain >= top),
            default=1,
        )
        return {"bounds": self.bounds.as_dict(), "steps": judged, "stop": stop, "ideal": ideal}
