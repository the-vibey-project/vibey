# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class InvalidLedgerRecord(VibeyError):
    """A JSON object that is not a ledger record. Names the field at fault.

    An exception type, so it has no interface beside it: a `Protocol` cannot be
    raised or caught, and the seam an error crosses is its type.
    """
