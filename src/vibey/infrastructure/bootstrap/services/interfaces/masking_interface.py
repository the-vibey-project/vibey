# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Masking` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class MaskingInterface(Protocol):
    @staticmethod
    def register_secret_keys(*names: str) -> None:
        """Extend the allowlist at runtime. Names are lowercased."""
        ...

    @staticmethod
    def mask_api_key(secret: str | None) -> str: ...

    @staticmethod
    def mask_bearer_token(token: str | None) -> str: ...

    @staticmethod
    def sanitize_for_log(value: str | None, *, max_len: int = ...) -> str:
        """Replace control chars (\\x00-\\x1f, \\x7f) with '?' and truncate."""
        ...

    @staticmethod
    def mask_email_address(email: str | None) -> str: ...

    @staticmethod
    def content_preview(text: str | bytes, max_len: int = ...) -> str: ...

    @staticmethod
    def safe_json_dumps(obj: Any) -> str: ...

    @staticmethod
    def mask_secrets_in_dict(d: dict[str, Any]) -> dict[str, Any]:
        """Shallow copy with secret-keyed values replaced by '***'."""
        ...
