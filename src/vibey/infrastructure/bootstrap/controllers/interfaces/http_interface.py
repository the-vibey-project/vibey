# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Http` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class HttpInterface(Protocol):
    @staticmethod
    def build_session(
        *,
        total_retries: int = ...,
        backoff_factor: float = ...,
        pool_connections: int = ...,
        pool_maxsize: int = ...,
    ) -> Any:
        """Return a ``requests.Session`` with urllib3 Retry mounted."""
        ...

    @staticmethod
    def request_with_retry(
        method: str,
        url: str,
        *,
        session: Any | None = ...,
        timeout: float = ...,
        headers: dict[str, str] | None = ...,
        allow_private: bool = ...,
        **kwargs: Any,
    ) -> Any:
        """Issue an HTTP request with default timeout, traceparent, and SSRF guard."""
        ...

    @staticmethod
    def normalize_pem(pem: str) -> str:
        """Normalize PEM strings mangled by env/Key Vault (spaces, CRLF)."""
        ...

    @staticmethod
    def write_temp_pem(pem: str, *, suffix: str = ...) -> str:
        """Write normalized PEM to a temp file; caller owns cleanup."""
        ...
