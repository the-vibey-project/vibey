# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import gzip
import secrets

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from vibey.application.engine.services.interfaces.state_cipher_interface import StateCipherInterface
from vibey.domain.engine.models.snapshot_unreadable import SnapshotUnreadable
from vibey.infrastructure.engine.models.aes_gcm_cipher import AesGcmCipher
from vibey.infrastructure.engine.services.interfaces.aes_gcm_state_cipher_interface import (
    AesGcmStateCipherInterface,
)


class AesGcmStateCipher(AesGcmStateCipherInterface, StateCipherInterface):
    """Implements `application/interfaces/state_sync.py::StateCipher`."""

    def __init__(self, key: bytes) -> None:
        if len(key) != AesGcmCipher.KEY_BYTES:
            raise ValueError(f"the state key must be {AesGcmCipher.KEY_BYTES} bytes")
        self._aead = AESGCM(key)

    def seal(self, plaintext: bytes) -> bytes:
        nonce = secrets.token_bytes(AesGcmCipher.NONCE_BYTES)
        packed = gzip.compress(plaintext, mtime=0)
        return AesGcmCipher.MAGIC + nonce + self._aead.encrypt(nonce, packed, AesGcmCipher.MAGIC)

    def open(self, sealed: bytes) -> bytes:
        if (
            not sealed.startswith(AesGcmCipher.MAGIC)
            or len(sealed) <= len(AesGcmCipher.MAGIC) + AesGcmCipher.NONCE_BYTES
        ):
            raise SnapshotUnreadable("the branch does not hold a sealed vibey state")
        nonce = sealed[len(AesGcmCipher.MAGIC) : len(AesGcmCipher.MAGIC) + AesGcmCipher.NONCE_BYTES]
        try:
            packed = self._aead.decrypt(
                nonce,
                sealed[len(AesGcmCipher.MAGIC) + AesGcmCipher.NONCE_BYTES :],
                AesGcmCipher.MAGIC,
            )
        except InvalidTag:
            raise SnapshotUnreadable(
                "the state key does not open the branch's state: it was sealed under another "
                "key, or changed after it was sealed"
            ) from None
        return gzip.decompress(packed)
