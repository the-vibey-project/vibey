# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Final

from vibey.infrastructure.gh.repositories.interfaces.estimate_ledger_interface import (
    EstimateLedgerInterface,
)


class EstimateLedger(EstimateLedgerInterface):
    """Append-only forecast and billing-ledger adapters.

    The forecast ledger is intentionally separate from GitHub's mutable issue
    objects.  Each record carries a source fingerprint and a digest-linked
    predecessor, so a human can inspect how an estimate changed and a refresh can
    be idempotent when nothing changed.  A conductor ledger export can be supplied
    as the billing source; its spend fields are interpreted with the same names as
    ``LedgerSpendRule``.
    """

    DELIVERY_ESTIMATE_LEDGER_FORMAT: Final = "vibey-delivery-estimate-ledger/v1"

    DEFAULT_ESTIMATE_LEDGER: Final = Path(".vibey/delivery-estimates.jsonl")

    DEFAULT_ESTIMATE_REPORT: Final = Path("docs/estimate.md")

    _GENESIS: Final = "0" * 64

    @staticmethod
    def _text(value: object, field: str) -> str:
        if not isinstance(value, str):
            raise TypeError(f"estimate ledger {field} must be text")
        return value

    @staticmethod
    def _digest(value: Mapping[str, object]) -> str:
        encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()
