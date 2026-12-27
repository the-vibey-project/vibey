# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class AesGcmCipher:
    """AesGcmStateCipher: what the `vibey-state` branch holds, sealed (ADR-0086).

    A sealed snapshot is `VBYSTAT1`, a fresh 96-bit nonce, and the gzip of the snapshot's
    canonical document encrypted with AES-256-GCM under the state key, the magic as associated
    data. GCM authenticates as well as hides: a snapshot sealed under another key, or changed
    by a single bit on the branch, does not open, and is reported as unreadable rather than
    read as an empty or a partial state. The nonce is fresh per seal, so the same rows sealed
    twice are different bytes; the sync compares what it opens, never what it pushes.
    """

    MAGIC: Final[bytes] = b"VBYSTAT1"

    NONCE_BYTES: Final[int] = 12

    KEY_BYTES: Final[int] = 32
