# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import base64
import secrets

from vibey.infrastructure.engine.models.aes_gcm_cipher import AesGcmCipher
from vibey.infrastructure.engine.services.interfaces.state_key_interface import StateKeyInterface


class StateKey(StateKeyInterface):
    """The state key's text form: 32 random bytes, base64url without padding."""

    @staticmethod
    def new() -> str:
        return (
            base64.urlsafe_b64encode(secrets.token_bytes(AesGcmCipher.KEY_BYTES))
            .rstrip(b"=")
            .decode()
        )

    @staticmethod
    def parse(text: str) -> bytes:
        cleaned = text.strip()
        try:
            key = base64.urlsafe_b64decode(cleaned + "=" * (-len(cleaned) % 4))
        except ValueError:
            key = b""
        if len(key) != AesGcmCipher.KEY_BYTES:
            raise ValueError(
                f"the state key is {AesGcmCipher.KEY_BYTES} bytes as base64url; `vibey state key --new` "
                "makes one"
            )
        return key
