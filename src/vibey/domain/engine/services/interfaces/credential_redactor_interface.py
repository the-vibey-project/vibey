# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contracts for the publication policy: what of the ledger the public may see.

Mirrors `vibey/domain/publication_policy.py` (ADR-0016). Interfaces declare; they
never consume. The domain types the seams are declared over are imported under
TYPE_CHECKING only.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class CredentialRedactorInterface(Protocol):
    """Replaces credential-shaped values in a payload. Pure: no I/O.

    The domain declares the seam; `infrastructure/ledger/redact.py` fills it, so the
    credential patterns stay in one place and the policy can still run them last.
    """

    def redact(self, payload: Mapping[str, object]) -> Mapping[str, object]:
        """The payload with every credential replaced by a marker."""
        ...
