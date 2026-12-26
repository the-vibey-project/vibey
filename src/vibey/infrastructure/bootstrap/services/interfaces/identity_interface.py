# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Identity` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.bootstrap.models.credential_kind import CredentialKind


@runtime_checkable
class IdentityInterface(Protocol):
    @staticmethod
    def credential_kind(
        *, tenant_id: str | None = ..., client_id: str | None = ..., client_secret: str | None = ...
    ) -> CredentialKind:
        """Inspect inputs + env to decide which kind ``build_credential`` would return."""
        ...

    @staticmethod
    def build_credential(
        *,
        tenant_id: str | None = ...,
        client_id: str | None = ...,
        client_secret: str | None = ...,
        prefer: CredentialKind | None = ...,
        token_file_path: str = ...,
    ) -> Any:
        """Build the preferred Azure credential for the current environment."""
        ...

    @staticmethod
    def credential_health(
        scopes: tuple[str, ...] = ..., credential_builder: Callable[[], Any] | None = None
    ) -> dict[str, Any]:
        """Acquire a token, measure latency, return a health-check dict."""
        ...

    @staticmethod
    def build_tenant_credential(
        tenant_id: str, *, app_client_id: str | None = ..., token_file_path: str = ...
    ) -> Any:
        """Build a ``WorkloadIdentityCredential`` scoped to *tenant_id*."""
        ...

    @staticmethod
    def build_tenant_credential_cached(
        tenant_id: str,
        scope: str,
        *,
        app_client_id: str | None = ...,
        credential_builder: Callable[..., Any] | None = None,
    ) -> str:
        """Return an access token for *tenant_id* / *scope*, using the cache."""
        ...
