# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `AttachmentClassifier` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.classification_result import ClassificationResult


@runtime_checkable
class AttachmentClassifierInterface(Protocol):
    def classify(
        self, *, filename: str, content_type: str | None, size_bytes: int, content: bytes
    ) -> ClassificationResult: ...
