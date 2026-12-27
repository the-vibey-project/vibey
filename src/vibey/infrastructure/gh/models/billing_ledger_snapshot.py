# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.billing_usage import BillingUsage


@dataclass(frozen=True, slots=True)
class BillingLedgerSnapshot:
    usage: BillingUsage
    problems: tuple[str, ...] = ()
