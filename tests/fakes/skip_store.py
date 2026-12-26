# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A skip store held in memory (implements `SkipStoreInterface`)."""

from vibey.domain.explorer.models.skip_record import SkipRecord


class InMemorySkipStore:
    """Appends only; the first record for a repository wins, whatever its case."""

    def __init__(self) -> None:
        self.records: list[SkipRecord] = []

    def append(self, record: SkipRecord) -> None:
        self.records.append(record)

    def get(self, repository: str) -> SkipRecord | None:
        wanted = repository.casefold()
        return next((r for r in self.records if r.repository.casefold() == wanted), None)
