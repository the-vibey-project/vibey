# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Lossless ledger tier coordination (vibey#114).

The manager never invents an empty history. A physical store is required at
construction time; reconciliation writes and verifies the compressed copy before
removing a raw copy, and all reads search both tiers.
"""

from __future__ import annotations


class TierRecordError(ValueError):
    """A compressed tier record failed its lossless decode or identity check."""
