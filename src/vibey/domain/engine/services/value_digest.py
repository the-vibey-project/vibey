# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib

from vibey.domain.engine.services.interfaces.value_digest_interface import ValueDigestInterface


class ValueDigest(ValueDigestInterface):
    """The digest an environment value is recorded as, so the key never holds a secret."""

    @staticmethod
    def of(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()
