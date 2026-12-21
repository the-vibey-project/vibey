# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The contract for finding and replacing people's private details in text.

Mirrors `vibey/domain/private_details.py` (ADR-0016). Interfaces declare; they never
consume. The domain types the seams are declared over are imported under TYPE_CHECKING only.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.models.private_detail_class import PrivateDetailClass
    from vibey.domain.engine.models.private_detail_match import PrivateDetailMatch


@runtime_checkable
class PrivateDetailPatternsInterface(Protocol):
    def is_private_key(self, key: str) -> bool:
        """Whether a mapping key names a private detail, such as `email` or `home_address`."""
        ...

    def find(self, text: str) -> tuple[PrivateDetailMatch, ...]:
        """Every private detail in `text`, non-overlapping and sorted by start."""
        ...

    def replace(self, text: str, marker: str) -> tuple[str, tuple[PrivateDetailClass, ...]]:
        """`text` with each private detail replaced by `marker`, and the classes found."""
        ...
