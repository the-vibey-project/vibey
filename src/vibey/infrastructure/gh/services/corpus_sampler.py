# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import itertools
import json
import random
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.services.interfaces.corpus_sampler_interface import (
    CorpusSamplerInterface,
)
from vibey.infrastructure.gh.services.pool_run import PoolRun
from vibey.infrastructure.gh.services.slots import Slots


class CorpusSampler(CorpusSamplerInterface):
    """Stratified, seeded, contiguous: the corpus a sweep replays.

    Strata are prompt depth at a segment's first turn (the recorded input tokens). Segments
    are allocated to strata in proportion to how many turns of the pool fall in each, by
    largest remainder, with at least `min_per_stratum` in every stratum that has any -- so
    the deep tail is always present, and how far the sample over-represents it is stated
    beside the population it was drawn from. Distinct runs are preferred within a stratum.
    """

    def __init__(
        self,
        *,
        segments: int,
        segment_length: int,
        strata: Sequence[int],
        min_per_stratum: int = 1,
        seed: int = 0,
    ) -> None:
        if segments < 1 or segment_length < 1:
            raise ValueError("segments and segment_length must be at least 1")
        self._segments = segments
        self._length = segment_length
        self._edges = sorted(strata)
        self._minimum = min_per_stratum
        self._seed = seed

    def label(self, tokens: int) -> str:
        lower = 0
        for edge in self._edges:
            if tokens < edge:
                return f"{lower}-{edge - 1}"
            lower = edge
        return f">={lower}"

    def labels(self) -> list[str]:
        bounds = [0, *self._edges]
        return [f"{a}-{b - 1}" for a, b in itertools.pairwise(bounds)] + [f">={bounds[-1]}"]

    def allocate(
        self, population: Mapping[str, int], available: Mapping[str, int]
    ) -> dict[str, int]:
        total = sum(population.values())
        labels = [label for label in self.labels() if available.get(label, 0)]
        if not labels or not total:
            return {}
        quotas = {label: self._segments * population.get(label, 0) / total for label in labels}
        counts = {label: int(quotas[label]) for label in labels}
        by_remainder = sorted(labels, key=lambda label: quotas[label] - counts[label], reverse=True)
        for label in by_remainder[: self._segments - sum(counts.values())]:
            counts[label] += 1
        for label in labels:
            counts[label] = max(counts[label], min(self._minimum, available[label]))
        while sum(counts.values()) > self._segments:
            over = [label for label in labels if counts[label] > self._minimum]
            if not over:
                break
            counts[max(over, key=lambda label: counts[label])] -= 1
        return {label: min(count, available[label]) for label, count in counts.items()}

    @staticmethod
    def _distinct_first(pool: list[tuple[int, int]]) -> list[tuple[int, int]]:
        """Candidates from runs not yet drawn first, then the rest, each in pool order."""
        used: set[int] = set()
        first: list[tuple[int, int]] = []
        rest: list[tuple[int, int]] = []
        for item in pool:
            (rest if item[0] in used else first).append(item)
            used.add(item[0])
        return first + rest

    def sample(self, runs: Sequence[PoolRun]) -> dict[str, Any]:
        population: Counter[str] = Counter()
        candidates: dict[str, list[tuple[int, int]]] = {}
        depths: list[int] = []
        for number, run in enumerate(runs):
            for index, turn in enumerate(run.turns):
                depth = int(turn.get("recorded_input_tokens", 0))
                depths.append(depth)
                label = self.label(depth)
                population[label] += 1
                if index + self._length <= len(run.turns):
                    candidates.setdefault(label, []).append((number, index))
        allocation = self.allocate(population, {k: len(v) for k, v in candidates.items()})
        rng = random.Random(self._seed)
        chosen: list[tuple[str, int, int]] = []
        for label in self.labels():
            pool = list(candidates.get(label, []))
            rng.shuffle(pool)
            picks = self._distinct_first(pool)[: allocation.get(label, 0)]
            chosen.extend((label, number, index) for number, index in picks)
        tools: dict[str, list[Any]] = {}
        segments = []
        for label, number, index in chosen:
            run = runs[number]
            ref = hashlib.sha256(json.dumps(run.tools, sort_keys=True).encode()).hexdigest()[:12]
            tools.setdefault(ref, run.tools)
            segments.append(
                {
                    "run": run.run,
                    "source": run.source,
                    "stratum": label,
                    "start_turn": int(run.turns[index].get("turn", index + 1)),
                    "tools_ref": ref,
                    "turns": [self._turn(run, k) for k in range(index, index + self._length)],
                }
            )
        total = len(depths)
        body = json.dumps(segments, sort_keys=True).encode()
        return {
            "schema": Slots.CORPUS_SCHEMA,
            "seed": self._seed,
            "segment_length": self._length,
            "strata": self._edges,
            "population": {"runs": len(runs), "turns": total, "by_stratum": dict(population)},
            "share_at_or_over": {
                str(edge): round(sum(d >= edge for d in depths) / total, 4) if total else 0.0
                for edge in self._edges
            },
            "allocation": allocation,
            "notes": sorted({note for run in runs for note in run.notes}),
            "tools": tools,
            "segments": segments,
            "sha256": hashlib.sha256(body).hexdigest(),
        }

    @staticmethod
    def _turn(run: PoolRun, k: int) -> dict[str, Any]:
        turn = run.turns[k]
        number = int(turn.get("turn", k + 1))
        return {
            "id": f"{run.run}#{number}",
            "turn": number,
            "recorded_input_tokens": int(turn.get("recorded_input_tokens", 0)),
            "recorded_output_tokens": int(turn.get("recorded_output_tokens", 0)),
            "messages": run.payload(k),
        }

    @staticmethod
    def resolve(corpus: Mapping[str, Any]) -> list[dict[str, Any]]:
        """The corpus's segments with each one's tool list inlined, as a replayer takes them."""
        tools = corpus.get("tools", {})
        return [
            {**segment, "tools": tools.get(segment.get("tools_ref"), [])}
            for segment in corpus["segments"]
        ]
