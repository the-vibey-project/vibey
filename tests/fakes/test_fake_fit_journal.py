# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from tests.fakes.fit_journal import InMemoryFitJournal
from vibey.infrastructure.gh.repositories.interfaces.fit_journal_interface import (
    FitJournalInterface,
)


def test_the_fit_journal_fake_keeps_entries_and_filters_by_kind() -> None:
    journal = InMemoryFitJournal()
    for entry in ({"kind": "a", "n": 1}, {"kind": "b"}, {"kind": "a", "n": 2}):
        journal.append(entry)

    assert isinstance(journal, FitJournalInterface)
    assert journal.path is None
    assert [e["n"] for e in journal.entries("a")] == [1, 2]
    assert [e["n"] for e in journal.entries("a", last=1)] == [2]
    assert journal.entries("a", last=0) == []
