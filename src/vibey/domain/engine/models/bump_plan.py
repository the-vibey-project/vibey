# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class BumpPlan:
    """What a bump moves, in the order the moved jobs take their bump numbers."""

    target: UUID
    moved: tuple[UUID, ...]
    """Jobs to give a bump number, dependencies before what needs them."""
    kept: tuple[UUID, ...] = ()
    """Dependencies already bumped. They keep the place they have."""
    named: bool = False
    """True when the target was already in the lane as another job's dependency and is
    now bumped by name: it keeps its place, and joins the named set."""
    swept: tuple[UUID, ...] = ()
    """Lane members the lane no longer derives -- left behind by a named job that was
    cancelled or failed with its dependencies unfinished -- cleared by this request."""
    skipped: tuple[UUID, ...] = ()
    """Jobs the sweep would clear but will not write: their phase is one this vibey does
    not know (vibey#287). They stay where they are, and the request says so."""
