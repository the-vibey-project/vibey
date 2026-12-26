# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.adapter_exclusion import AdapterExclusion
from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.loop import Loop


@dataclass(frozen=True, slots=True)
class LoopDecision:
    """The outer rotation layer's answer (ADR-0046 §2): the loop that takes the job, its
    candidates, and why each sovereign adapter could not take the job -- what a paid fallback
    declares when ``loop_id`` is paidloop."""

    loop_id: Loop
    candidates: tuple[Candidate, ...]
    sovereign_exclusions: tuple[AdapterExclusion, ...]
