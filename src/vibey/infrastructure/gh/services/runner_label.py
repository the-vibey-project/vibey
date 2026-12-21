# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.runner_label_interface import RunnerLabelInterface


@dataclass(frozen=True)
class RunnerLabel(RunnerLabelInterface):
    """Which runner a review ran on, as its environment states it (`RunnerLabelInterface`,
    by shape: a frozen dataclass cannot inherit a protocol's read-only properties)."""

    environment: str = ""
    os: str = ""
    arch: str = ""
    name: str = ""

    @classmethod
    def from_environ(cls, environ: Mapping[str, str]) -> RunnerLabel:
        from vibey.infrastructure.gh.services.review_timings import ReviewTimings

        return cls(
            **{
                key: str(environ.get(variable, ""))
                for key, variable in ReviewTimings.RUNNER_VARIABLES.items()
            }
        )

    @classmethod
    def from_record(cls, said: object) -> RunnerLabel:
        """The label a record carries; nothing stated for anything that is not a string."""
        from vibey.infrastructure.gh.services.review_timings import ReviewTimings

        if not isinstance(said, Mapping):
            return cls()
        return cls(
            **{
                key: value
                for key in ReviewTimings.RUNNER_VARIABLES
                if isinstance(value := said.get(key), str)
            }
        )

    def as_json(self) -> dict[str, str]:
        from vibey.infrastructure.gh.services.review_timings import ReviewTimings

        return {
            key: getattr(self, key) for key in ReviewTimings.RUNNER_VARIABLES if getattr(self, key)
        }

    def describe(self, *, with_name: bool = False) -> str:
        words = [word for word in (self.environment, self.os, self.arch) if word]
        if with_name and self.name:
            words.append(self.name)
        return " ".join(words) or "a runner that stated nothing about itself"
