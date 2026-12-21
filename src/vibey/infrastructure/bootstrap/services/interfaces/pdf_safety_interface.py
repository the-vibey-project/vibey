# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PdfSafety` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class PdfSafetyInterface(Protocol):
    @staticmethod
    def sanitize_pdf_for_passthrough(reader: Any) -> Any:
        """Strip executable / network-bearing entries from a PdfReader."""
        ...
