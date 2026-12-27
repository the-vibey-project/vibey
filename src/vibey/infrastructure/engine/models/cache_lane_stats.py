# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What the cache lane did since its counters were last reset."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CacheLaneStats:
    memo_hits: int
    memo_misses: int
    batches: int
    batched_reads: int
    generation: int
    """Writes seen. It guards the memo's coherence, so a reset leaves it alone."""
