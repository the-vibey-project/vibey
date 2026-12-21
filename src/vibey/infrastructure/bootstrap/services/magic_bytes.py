# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import PurePosixPath
from typing import Literal

from vibey.infrastructure.bootstrap.services.interfaces.magic_bytes_interface import (
    MagicBytesInterface,
)


class MagicBytes(MagicBytesInterface):
    """Magic-byte classifier (authoritative — final gate in the pipeline).

    When the extension says PDF and the bytes say something else, the bytes win.
    This catches `evil.exe` renamed to `report.pdf` with the right MIME — the
    extension and MIME gates can be lied to; the leading bytes cannot.
    """

    ClassifiedKind = Literal["pdf", "zip", "gzip", "png", "jpeg", "reject"]

    _SIGNATURES: dict[ClassifiedKind, tuple[bytes, ...]] = {
        "pdf": (b"%PDF-",),
        "zip": (b"PK\x03\x04",),
        "gzip": (b"\x1f\x8b",),
        "png": (b"\x89PNG\r\n\x1a\n",),
        "jpeg": (b"\xff\xd8\xff",),
    }

    _EXTENSION_TO_KIND: dict[str, ClassifiedKind] = {
        ".pdf": "pdf",
        ".zip": "zip",
        ".gz": "gzip",
        ".png": "png",
        ".jpg": "jpeg",
        ".jpeg": "jpeg",
    }

    @staticmethod
    def classify_bytes(
        content: bytes,
        *,
        allowed: tuple[MagicBytes.ClassifiedKind, ...] = ("pdf", "zip"),
    ) -> MagicBytes.ClassifiedKind:
        """Match the leading bytes against the signature table.

        Returns the first matched kind that's in ``allowed``; otherwise ``"reject"``.
        """
        if not isinstance(content, (bytes, bytearray)):
            return "reject"
        head = bytes(content[:16])
        for kind, sigs in MagicBytes._SIGNATURES.items():
            if kind not in allowed:
                continue
            for sig in sigs:
                if head.startswith(sig):
                    return kind
        return "reject"

    @staticmethod
    def extension_matches_kind(filename: str, kind: MagicBytes.ClassifiedKind) -> bool:
        """Audit helper — is the filename's extension consistent with the bytes?"""
        if not filename or kind == "reject":
            return False
        suffix = PurePosixPath(filename).suffix.lower()
        expected = MagicBytes._EXTENSION_TO_KIND.get(suffix)
        return expected == kind
