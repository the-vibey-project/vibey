# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.models.oversized_attachment_error import (
    OversizedAttachmentError,
)
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.size_interface import SizeInterface


class Size(SizeInterface):
    """Size-cap gate. Raises ``OversizedAttachmentError`` over the cap."""

    DEFAULT_MAX_PDF_BYTES = 150 * 1024 * 1024

    DEFAULT_MAX_ZIP_UNCOMPRESSED_BYTES = 500 * 1024 * 1024

    @staticmethod
    def enforce_size_cap(
        *,
        size_bytes: int,
        cap_bytes: int,
        filename: str,
        counter_name: str | None = None,
    ) -> None:
        """Raise :class:`OversizedAttachmentError` when ``size_bytes > cap_bytes``."""
        if size_bytes > cap_bytes:
            if counter_name:
                Counters.bump_counter(counter_name)
            raise OversizedAttachmentError(
                f"attachment {filename!r} is {size_bytes} bytes; exceeds cap of {cap_bytes} bytes"
            )
