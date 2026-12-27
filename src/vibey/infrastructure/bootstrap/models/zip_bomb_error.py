# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.models.oversized_attachment_error import (
    OversizedAttachmentError,
)


class ZipBombError(OversizedAttachmentError):
    """Archive contains too many entries or excessive declared uncompressed size."""
