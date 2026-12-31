# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `vibey new` was asked to build without planning."""

from dataclasses import dataclass

from vibey.domain.engine.models.direct_build import DirectBuild
from vibey.domain.engine.services.design_spec import DesignSpec


@dataclass(frozen=True, slots=True)
class DirectStart:
    spec: DesignSpec | None
    """None when the person's own reviewed spec is the design."""
    direct: DirectBuild
    checks: tuple[str, ...]
    """Every command BUILD will prove the work with."""
    source: str
    """Where those commands came from: `flag`, `gates`, `detected`, `written` or `plan`."""
