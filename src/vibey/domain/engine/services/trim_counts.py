# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.trim_counts_interface import TrimCountsInterface


@dataclass(frozen=True, slots=True)
class TrimCounts(TrimCountsInterface):
    """What the policy removed from inside published records."""

    fields: int = 0
    paths: int = 0
    emails: int = 0
    credentials: int = 0

    @property
    def total(self) -> int:
        return self.fields + self.paths + self.emails + self.credentials

    def plus(self, other: TrimCountsInterface) -> "TrimCounts":
        return TrimCounts(
            fields=self.fields + other.fields,
            paths=self.paths + other.paths,
            emails=self.emails + other.emails,
            credentials=self.credentials + other.credentials,
        )
