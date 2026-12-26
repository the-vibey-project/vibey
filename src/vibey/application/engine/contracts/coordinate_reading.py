# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CoordinateReading:
    """One feasibility coordinate a conductor probe measured (#134).

    A material and a property in vibey-gh's vocabulary, a value on 0..1 where 1 is
    peak or None for unknown, and always the source that says how it was read or
    why it could not be.
    """

    material: str
    prop: str
    value: float | None
    source: str
