# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class InvalidLedgerShard(VibeyError):
    """A file or value that is not a shard this build can publish. Says why.

    The exception remains the concrete type callers catch; its diagnostic
    surface is declared by ``InvalidLedgerShardInterface`` for code that only
    needs to inspect an error crossing the application boundary.
    """
