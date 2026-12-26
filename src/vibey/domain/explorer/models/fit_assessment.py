# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether a repository is one the family can work in, check by check."""

from dataclasses import dataclass, fields


@dataclass(frozen=True, slots=True)
class FitAssessment:
    """Six booleans, in the order runbook 21 lists them."""

    language_supported: bool
    has_tests: bool
    layered: bool
    interface_shaped: bool
    reproducible_locally: bool
    dependencies_installable: bool

    @property
    def failed(self) -> tuple[str, ...]:
        return tuple(f.name for f in fields(self) if not getattr(self, f.name))
