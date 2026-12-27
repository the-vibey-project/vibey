# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One loop as the loop doctor is asked to check it (ADR-0046 §3-§4)."""

from __future__ import annotations

from dataclasses import dataclass

from vibey.domain.engine.models.loop import Loop


@dataclass(frozen=True, slots=True)
class LoopCheck:
    """`seats` are declared names: model names for sovereignloop, engine ids for paidloop.
    `residency` is True for sovereignloop, which consumes only its resident seat."""

    loop_id: Loop
    seats: tuple[str, ...]
    residency: bool
