# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import base64
import hashlib
import hmac
import os
from typing import ClassVar

from vibey.infrastructure.engine.repositories.interfaces.scram_verifier_interface import (
    ScramVerifierInterface,
)


class ScramVerifier(ScramVerifierInterface):
    """A SCRAM-SHA-256 verifier computed here, so `CREATE ROLE` never carries the
    plaintext -- which lands in the server log on an error, or with `log_statement`
    set to `ddl` (review of #1100). RFC 5803's form, the one PostgreSQL stores.

    Declared by `interfaces/ledger_guard_interface.py`.
    """

    ITERATIONS: ClassVar[int] = 4096

    @staticmethod
    def compute(password: str, *, salt: bytes | None = None, iterations: int = 4096) -> str:
        salt = os.urandom(16) if salt is None else salt
        salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
        client_key = hmac.new(salted, b"Client Key", "sha256").digest()
        server_key = hmac.new(salted, b"Server Key", "sha256").digest()
        b64 = base64.b64encode
        return (
            f"SCRAM-SHA-256${iterations}:{b64(salt).decode()}$"
            f"{b64(hashlib.sha256(client_key).digest()).decode()}:{b64(server_key).decode()}"
        )
