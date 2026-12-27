# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.services.interfaces.timings_group_interface import (
    TimingsGroupInterface,
)
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome
from vibey.infrastructure.gh.services.review_timings import ReviewTimings

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.runner_label import RunnerLabel


@dataclass(frozen=True)
class TimingsGroup(TimingsGroupInterface):
    """The requests of every record made by one model on one kind of runner, and what they
    show (`TimingsGroupInterface`, by shape). Rates are Ollama's own counters, from answered
    requests only, never from a slot probe; percentiles are nearest-rank."""

    model: str
    runner: RunnerLabel
    records: int
    untimed: int
    entries: tuple[Mapping[str, Any], ...]
    names: tuple[str, ...] = ()
    minimum: int = ReviewTimings.MINIMUM_OBSERVATIONS
    with_name: bool = False

    # ------------------------------------------------------------------ the arithmetic

    @staticmethod
    def percentile(values: Sequence[float], fraction: float) -> float:
        """The nearest-rank percentile: the smallest value at least `fraction` of the values
        are no greater than. Never interpolated, so it is always a value that was observed."""
        ordered = sorted(values)
        return ordered[max(1, math.ceil(fraction * len(ordered))) - 1]

    @classmethod
    def spread(cls, values: Sequence[float]) -> dict[str, Any] | None:
        if not values:
            return None
        return {
            "n": len(values),
            "median": round(statistics.median(values), 3),
            "p10": round(cls.percentile(values, 0.10), 3),
            "p90": round(cls.percentile(values, 0.90), 3),
        }

    # ------------------------------------------------------------------ what was asked

    def _of(self, kind: str) -> list[Mapping[str, Any]]:
        return [entry for entry in self.entries if entry.get("kind") == kind]

    @staticmethod
    def _figures(entry: Mapping[str, Any]) -> Mapping[str, Any]:
        figures = entry.get("ollama")
        return figures if isinstance(figures, Mapping) else {}

    @staticmethod
    def _positive(value: object) -> float | None:
        if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
            return None
        return float(value)

    def observed(self) -> list[Mapping[str, Any]]:
        """Every finished review request the model answered with both of its rates."""
        return [
            entry
            for entry in self._of(ReviewTimings.REQUEST)
            if entry.get("finished") is True
            and self._positive(self._figures(entry).get("prompt_tokens_per_second")) is not None
            and self._positive(self._figures(entry).get("output_tokens_per_second")) is not None
        ]

    def _rates(self, name: str) -> list[float]:
        return [float(self._figures(entry)[name]) for entry in self.observed()]

    @staticmethod
    def _codes(entries: Sequence[Mapping[str, Any]], answered: str) -> dict[str, int]:
        tally = Counter(
            str(entry.get("code") or answered) for entry in entries if entry.get("finished") is True
        )
        return dict(sorted(tally.items(), key=lambda item: (-item[1], item[0])))

    def timed_out(self) -> list[dict[str, Any]]:
        """Every review request that ran out of time, smallest prompt first."""
        found = [
            {
                "prompt_tokens_estimated": entry.get("prompt_tokens_estimated"),
                "deadline_seconds": entry.get("deadline_seconds"),
                "elapsed_seconds": entry.get("elapsed_seconds"),
            }
            for entry in self._of(ReviewTimings.REQUEST)
            if entry.get("code") == ReviewOutcome.MODEL_TIMEOUT
        ]
        return sorted(found, key=lambda said: self._positive(said["prompt_tokens_estimated"]) or 0)

    def declared(self) -> list[dict[str, Any]]:
        """Each distinct basis the requests' deadlines were derived from."""
        seen: dict[tuple[Any, ...], dict[str, Any]] = {}
        for entry in self._of(ReviewTimings.REQUEST):
            basis = entry.get("deadline")
            if not isinstance(basis, Mapping):
                continue
            said = {
                key: basis.get(key)
                for key in ("prompt_tokens_per_second", "output_tokens_per_second", "floor_seconds")
            }
            seen.setdefault(tuple(said.values()), said)
        return [seen[key] for key in sorted(seen, key=repr)]

    def suggestion(self) -> dict[str, Any]:
        """The rates a deadline could be scaled from: the 10th percentile of each observed
        rate, rounded down and never under 1 -- conservative, since a deadline too short
        costs the verdict and one too long costs only time. Only from at least `minimum`
        answered requests; below that there is not enough data to suggest anything."""
        observations = len(self.observed())
        said: dict[str, Any] = {
            "enough": observations >= self.minimum,
            "observations": observations,
            "minimum": self.minimum,
            "prompt_tokens_per_second": None,
            "output_tokens_per_second": None,
        }
        if said["enough"]:
            for name in ("prompt_tokens_per_second", "output_tokens_per_second"):
                said[name] = max(1, math.floor(self.percentile(self._rates(name), 0.10)))
        return said

    # ------------------------------------------------------------------ the report

    def as_json(self) -> dict[str, Any]:
        requests = self._of(ReviewTimings.REQUEST)
        probes = self._of(ReviewTimings.SLOT_PROBE)
        observed = self.observed()
        counted = [
            float(self._figures(entry)["prompt_eval_count"])
            / float(entry["prompt_tokens_estimated"])
            for entry in observed
            if self._positive(self._figures(entry).get("prompt_eval_count")) is not None
            and self._positive(entry.get("prompt_tokens_estimated")) is not None
        ]
        loads = [
            float(load)
            for entry in self.entries
            if (load := self._positive(self._figures(entry).get("load_seconds"))) is not None
        ]
        return {
            "model": self.model,
            "runner": self.runner.as_json(),
            "runner_names": list(self.names),
            "records": self.records,
            "records_without_timings": self.untimed,
            "requests": len(requests),
            "unfinished": sum(1 for entry in requests if entry.get("finished") is not True),
            "request_codes": self._codes(requests, ReviewOutcome.REVIEWED),
            "slot_probes": len(probes),
            "slot_probe_codes": self._codes(probes, "answered"),
            "answered": len(observed),
            "prompt_tokens_per_second": self.spread(self._rates("prompt_tokens_per_second")),
            "output_tokens_per_second": self.spread(self._rates("output_tokens_per_second")),
            "prompt_tokens_counted_per_estimated": self.spread(counted),
            "load_seconds": self.spread(loads),
            "timed_out": self.timed_out(),
            "declared": self.declared(),
            "suggestion": self.suggestion(),
        }

    @staticmethod
    def _said(spread: Mapping[str, Any] | None, unit: str) -> str:
        if spread is None:
            return f"{unit}: none observed"
        return (
            f"{unit}: median {spread['median']}, p10 {spread['p10']}, p90 {spread['p90']}"
            f" (from {spread['n']})"
        )

    @staticmethod
    def _tally(counts: Mapping[str, int]) -> str:
        return ", ".join(f"{name} {count}" for name, count in counts.items()) or "none"

    def render(self) -> list[str]:
        said = self.as_json()
        names = f" ({len(self.names)} runner name(s))" if self.names and not self.with_name else ""
        lines = [f"{self.model} on {self.runner.describe(with_name=self.with_name)}{names}"]
        lines.append(
            f"  {said['records']} record(s), {said['records_without_timings']} with no request"
            f" timings; {said['requests']} request(s), {said['unfinished']} unfinished;"
            f" {said['slot_probes']} slot probe(s)"
        )
        lines.append(f"  request outcomes: {self._tally(said['request_codes'])}")
        if said["slot_probes"]:
            lines.append(f"  slot probe outcomes: {self._tally(said['slot_probe_codes'])}")
        lines.append("  " + self._said(said["prompt_tokens_per_second"], "prompt tokens/s"))
        lines.append("  " + self._said(said["output_tokens_per_second"], "output tokens/s"))
        lines.append(
            "  "
            + self._said(
                said["prompt_tokens_counted_per_estimated"],
                "prompt tokens Ollama counted per token estimated",
            )
        )
        lines.append("  " + self._said(said["load_seconds"], "model load seconds"))
        timed_out = said["timed_out"]
        if timed_out:
            lines.append(f"  timed out: {len(timed_out)}, at")
            for each in timed_out:
                lines.append(
                    f"    ~{each['prompt_tokens_estimated']} estimated prompt tokens"
                    f" (deadline {each['deadline_seconds']}s, ran {each['elapsed_seconds']}s)"
                )
        else:
            lines.append("  timed out: none")
        for basis in said["declared"]:
            if basis["prompt_tokens_per_second"]:
                lines.append(
                    "  deadlines were scaled at --prompt-tokens-per-second"
                    f" {basis['prompt_tokens_per_second']} --output-tokens-per-second"
                    f" {basis['output_tokens_per_second']}, never under"
                    f" {basis['floor_seconds']}s"
                )
            else:
                lines.append(f"  deadlines were the fixed timeout of {basis['floor_seconds']}s")
        suggestion = said["suggestion"]
        if suggestion["enough"]:
            lines.append(
                f"  suggested: --prompt-tokens-per-second {suggestion['prompt_tokens_per_second']}"
                f" --output-tokens-per-second {suggestion['output_tokens_per_second']}"
                f" (a suggestion from {suggestion['observations']} answered request(s): the"
                " 10th percentile of each observed rate, rounded down)"
            )
        else:
            lines.append(
                f"  suggested: not enough data -- {suggestion['observations']} answered"
                f" request(s), at least {suggestion['minimum']} needed"
            )
        return lines
