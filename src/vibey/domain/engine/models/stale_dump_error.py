# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from vibey.domain.engine.models.dump_release import DumpRelease


class StaleDumpError(RuntimeError):
    """The source offered a dump that is not newer than the one already held."""

    def __init__(self, offered: DumpRelease, held: DumpRelease) -> None:
        super().__init__(
            f"corpus {offered.corpus}: the offered dump of {offered.dumped_on.isoformat()} "
            f"({offered.digest}) is not newer than the held dump of "
            f"{held.dumped_on.isoformat()} ({held.digest})"
        )
        self.offered = offered
        self.held = held
