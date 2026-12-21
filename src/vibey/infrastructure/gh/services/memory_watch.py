# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import itertools
import threading
from collections.abc import Mapping
from typing import Any, Self

from vibey.infrastructure.gh.models.host_sample import HostSample
from vibey.infrastructure.gh.services.interfaces.host_memory_sampler_interface import (
    HostMemorySamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.memory_watch_interface import MemoryWatchInterface
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.slots import Slots


class MemoryWatch(MemoryWatchInterface):
    """Samples the host, and the residency of every named runner, while a step runs.

    A background thread takes one sample every `interval_s`; `sample_once` is the same
    reading taken on demand, so a test drives it without a thread or a clock.
    """

    def __init__(
        self,
        sampler: HostMemorySamplerInterface,
        clients: Mapping[str, OllamaClientInterface],
        *,
        interval_s: float = 1.0,
    ) -> None:
        self._sampler = sampler
        self._clients = dict(clients)
        self._interval_s = interval_s
        self.samples: list[HostSample] = []
        self.residency: dict[str, list[list[tuple[str, int, int]] | None]] = {
            label: [] for label in self._clients
        }
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def sample_once(self) -> None:
        self.samples.append(self._sampler.sample())
        for label, client in self._clients.items():
            loaded = client.loaded()
            self.residency[label].append(
                None
                if loaded is None
                else sorted(
                    (
                        str(entry.get("name", "")),
                        int(entry.get("size", 0) or 0),
                        int(entry.get("context_length", 0) or 0),
                    )
                    for entry in loaded
                )
            )

    def _loop(self) -> None:
        while not self._stop.wait(self._interval_s):
            self.sample_once()

    def __enter__(self) -> Self:
        self.sample_once()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        self.sample_once()

    def summary(self) -> dict[str, Any]:
        readable = [sample for sample in self.samples if sample.readable]
        if not readable:
            return {"samples": len(self.samples), "readable": False, "residency": self._residency()}
        first, last = readable[0], readable[-1]
        minutes = max((last.at - first.at) / 60, 1e-9)
        frees = [sample.free_percent for sample in readable if sample.free_percent is not None]
        return {
            "samples": len(self.samples),
            "readable": True,
            "duration_s": round(last.at - first.at, 1),
            "wired_start_bytes": first.wired_bytes,
            "wired_peak_bytes": max(sample.wired_bytes for sample in readable),
            "free_percent_min": min(frees) if frees else None,
            "swapins": last.swapins - first.swapins,
            "swapouts": last.swapouts - first.swapouts,
            "swapout_mb_per_minute": round(
                (last.swapouts - first.swapouts) * last.page_bytes / 1e6 / minutes, 2
            ),
            "swapin_mb_per_minute": round(
                (last.swapins - first.swapins) * last.page_bytes / 1e6 / minutes, 2
            ),
            "residency": self._residency(),
            # Seconds, wired GB, free %, swap-ins and swap-outs since the first reading: a
            # burst on load and a sustained thrash read alike in a rate, never in this.
            "timeline": [
                [
                    round(sample.at - first.at, 1),
                    round(sample.wired_bytes / Slots.GB, 3),
                    sample.free_percent,
                    sample.swapins - first.swapins,
                    sample.swapouts - first.swapouts,
                ]
                for sample in readable
            ],
        }

    def _residency(self) -> dict[str, dict[str, Any]]:
        """Per runner: every model seen resident, how often it could not be read, and how
        many times what was resident changed between two readings."""
        out: dict[str, dict[str, Any]] = {}
        for label, readings in self.residency.items():
            seen = [reading for reading in readings if reading is not None]
            changes = sum(1 for before, after in itertools.pairwise(seen) if before != after)
            out[label] = {
                "models": sorted({name for reading in seen for name, _, _ in reading}),
                "unreadable": len(readings) - len(seen),
                "changes": changes,
                "last": [list(item) for item in seen[-1]] if seen else None,
            }
        return out
