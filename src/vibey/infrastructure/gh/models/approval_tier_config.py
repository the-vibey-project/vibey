# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ApprovalTierConfig:
    """One rung of a lane's path hierarchy: the paths it covers and what it demands.

    A tier is how a lane says "this kind of path needs this much". The demands are only ever
    additions to the grant (12.f): they can make a pull request harder to approve, never
    easier, and `forbidden_paths` stays the floor beneath every tier.
    """

    name: str
    # Globs over the changed paths, matched the way `forbidden_paths` is.
    paths: tuple[str, ...]
    # The most files a pull request may change in this tier. 0 means no limit, which a tier
    # must say on purpose: a limit left out is a decision taken for the next adopter.
    max_files: int = 0
    # When the tier is touched, at least one changed path in the pull request (anywhere) must
    # match one of these globs: code does not land without a test beside it. Empty asks for none.
    paired_tests: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if not self.name:
            raise ValueError("an approval tier needs a name")
        if not self.paths:
            raise ValueError(f"approval tier {self.name!r} must name paths")
        InfrastructureGhConfig._unique_nonempty(f"approval tier {self.name!r} paths", self.paths)
        InfrastructureGhConfig._unique_nonempty(
            f"approval tier {self.name!r} paired_tests", self.paired_tests
        )
        if isinstance(self.max_files, bool) or not isinstance(self.max_files, int):
            raise TypeError(f"approval tier {self.name!r} max_files must be a whole number")
        if self.max_files < 0:
            raise ValueError(f"approval tier {self.name!r} max_files must not be negative")
