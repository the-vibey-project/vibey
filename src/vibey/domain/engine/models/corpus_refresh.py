# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass

from vibey.domain.engine.models.dump_release import DumpRelease


@dataclass(frozen=True, slots=True)
class CorpusRefresh:
    """What one refresh did: the release the corpus is now at, what it replaced on the
    record, and whether it installed or recorded anything."""

    release: DumpRelease
    previous: DumpRelease | None
    installed: bool
    recorded: bool
