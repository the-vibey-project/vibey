# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.models.credential_kind import CredentialKind
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.decorators import Decorators
from vibey.infrastructure.bootstrap.services.interfaces.identity_interface import IdentityInterface


class Identity(IdentityInterface):
    """Workload Identity / DefaultAzureCredential wrapper.

    Single source of truth for "which Azure credential should this process
    use." Replaces ad-hoc ``DefaultAzureCredential()`` instantiation across an
    app and codifies the WorkloadIdentity-first preference (no client secrets
    in pod env in production).
    """

    _logger = logging.getLogger(__name__)

    AZURE_TOKEN_AUDIENCE = "api://AzureADTokenExchange"

    _DEFAULT_TOKEN_FILE = "/var/run/secrets/azure/tokens/azure-identity-token"

    _TOKEN_EARLY_REFRESH_SECS = 300  # 5 minutes

    @staticmethod
    def credential_kind(
        *,
        tenant_id: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
    ) -> CredentialKind:
        """Inspect inputs + env to decide which kind ``build_credential`` would return.

        Does not actually construct a credential — useful for /api/health probes.
        """
        tenant = tenant_id or os.environ.get("AZURE_TENANT_ID", "").strip()
        client = client_id or os.environ.get("AZURE_CLIENT_ID", "").strip()
        secret = client_secret or os.environ.get("AZURE_CLIENT_SECRET", "")
        if secret:
            return CredentialKind.CLIENT_SECRET
        if tenant and client:
            return CredentialKind.WORKLOAD_IDENTITY
        return CredentialKind.DEFAULT

    @staticmethod
    def build_credential(
        *,
        tenant_id: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        prefer: CredentialKind | None = None,
        token_file_path: str = _DEFAULT_TOKEN_FILE,
    ) -> Any:
        """Build the preferred Azure credential for the current environment.

        Resolution order (when ``prefer`` is None):
        1. ``ClientSecretCredential`` when ``client_secret`` (or env) is set.
        2. ``WorkloadIdentityCredential`` when ``tenant_id`` and ``client_id``
           are set but secret is empty.
        3. ``DefaultAzureCredential`` as last-resort fallback.
        """
        try:
            from azure.identity import (  # type: ignore[import-not-found]
                ClientSecretCredential,
                DefaultAzureCredential,
                WorkloadIdentityCredential,
            )
        except ImportError as exc:  # pragma: no cover
            raise ImportError("build_credential requires azure-identity (in core deps)") from exc

        tenant = tenant_id or os.environ.get("AZURE_TENANT_ID", "").strip() or None
        client = client_id or os.environ.get("AZURE_CLIENT_ID", "").strip() or None
        secret = (
            client_secret
            if client_secret is not None
            else os.environ.get("AZURE_CLIENT_SECRET", "")
        )

        kind: CredentialKind
        if prefer is CredentialKind.CLIENT_SECRET or (prefer is None and secret):
            if not (tenant and client and secret):
                raise ValueError(
                    "ClientSecretCredential requires tenant_id, client_id, and client_secret"
                )
            cred: Any = ClientSecretCredential(tenant, client, secret)
            kind = CredentialKind.CLIENT_SECRET
        elif prefer is CredentialKind.WORKLOAD_IDENTITY or (prefer is None and tenant and client):
            cred = WorkloadIdentityCredential(
                tenant_id=tenant,
                client_id=client,
                token_file_path=token_file_path,
            )
            kind = CredentialKind.WORKLOAD_IDENTITY
        else:
            cred = DefaultAzureCredential()
            kind = CredentialKind.DEFAULT

        Identity._logger.info(
            "Credential built",
            extra={
                "operation": "identity.build_credential",
                "kind": kind.value,
                "tenant_id": tenant or "(unset)",
                "client_id": client or "(unset)",
                "client_secret_present": bool(secret),
            },
        )
        Counters.bump_counter(f"identity.credential_built.{kind.value}")
        return cred

    @staticmethod
    def _mock_enabled() -> bool:
        return os.environ.get("USE_MOCK_BOOTSTRAP", "").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

    @staticmethod
    @Decorators.traced(operation="identity.credential_health", alert_on_error="warn")
    def credential_health(
        scopes: tuple[str, ...] = ("https://management.azure.com/.default",),
        credential_builder: Callable[[], Any] | None = None,
    ) -> dict[str, Any]:
        """Acquire a token, measure latency, return a health-check dict."""
        if Identity._mock_enabled():
            return {"status": "ok", "mock": True}

        kind = Identity.credential_kind()
        try:
            cred = (credential_builder or Identity.build_credential)()
        except Exception as exc:  # noqa: BLE001
            return {"status": "error", "kind": kind.value, "message": str(exc)[:200]}

        start = time.monotonic()
        try:
            token = cred.get_token(*scopes)
            latency_ms = int((time.monotonic() - start) * 1000)
            scope_short = scopes[0].rsplit("/", 1)[-1] if scopes else "unknown"
            Counters.bump_counter(f"identity.token_acquired.{scope_short}")
            return {
                "status": "ok",
                "kind": kind.value,
                "latency_ms": latency_ms,
                "expires_on": getattr(token, "expires_on", None),
            }
        except Exception as exc:  # noqa: BLE001
            Counters.bump_counter("identity.token_failed")
            return {
                "status": "error",
                "kind": kind.value,
                "message": str(exc)[:200],
            }

    @staticmethod
    def build_tenant_credential(
        tenant_id: str,
        *,
        app_client_id: str | None = None,
        token_file_path: str = _DEFAULT_TOKEN_FILE,
    ) -> Any:
        """Build a ``WorkloadIdentityCredential`` scoped to *tenant_id*.

        Zero-secret — uses the federated token file on disk.  Designed for
        multi-tenant Entra applications that need to acquire per-customer-tenant
        Graph (or ARM) tokens from a single registered app.

        Args:
            tenant_id: The target customer / resource tenant.
            app_client_id: The multi-tenant app's client ID.  Falls back to
                ``AZURE_CLIENT_ID`` env if not supplied.
            token_file_path: Path to the federated token file written by the
                Azure Workload Identity webhook.  Defaults to the standard
                AKS path.

        Returns:
            A ``WorkloadIdentityCredential`` instance.

        Raises:
            ValueError: If no client ID can be resolved.
            ImportError: If ``azure-identity`` is not installed.
        """
        try:
            from azure.identity import WorkloadIdentityCredential  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "build_tenant_credential requires azure-identity (in core deps)"
            ) from exc

        client = app_client_id or os.environ.get("AZURE_CLIENT_ID", "").strip() or None
        if not client:
            raise ValueError(
                "build_tenant_credential requires app_client_id or AZURE_CLIENT_ID env var"
            )

        Identity._logger.info(
            "Tenant credential built",
            extra={
                "operation": "identity.build_tenant_credential",
                "tenant_id": tenant_id,
                "client_id": client,
                "token_file_path": token_file_path,
            },
        )
        Counters.bump_counter("identity.credential_built.tenant_workload_identity")
        return WorkloadIdentityCredential(
            tenant_id=tenant_id,
            client_id=client,
            token_file_path=token_file_path,
        )

    _TOKEN_CACHE: dict[tuple[str, str], dict[str, Any]] = {}

    _TOKEN_CACHE_LOCK = threading.Lock()

    _TOKEN_CACHE_MAX_SIZE_DEFAULT = 500

    @staticmethod
    def _token_cache_max_size() -> int:
        """Read TOKEN_CACHE_MAX_SIZE from env, fallback to 500."""
        raw = os.environ.get("TOKEN_CACHE_MAX_SIZE", "").strip()
        if raw.isdigit():
            return max(1, int(raw))
        return Identity._TOKEN_CACHE_MAX_SIZE_DEFAULT

    @staticmethod
    def _reset_token_cache() -> None:
        """Clear the in-process token cache.  Only callable when
        ``AZURE_BOOTSTRAP_ALLOW_RESET=1`` (test environments only).
        """
        if os.environ.get("AZURE_BOOTSTRAP_ALLOW_RESET", "").strip() != "1":
            raise RuntimeError(
                "_reset_token_cache() is only available when AZURE_BOOTSTRAP_ALLOW_RESET=1"
            )
        with Identity._TOKEN_CACHE_LOCK:
            Identity._TOKEN_CACHE.clear()

    @staticmethod
    def build_tenant_credential_cached(
        tenant_id: str,
        scope: str,
        *,
        app_client_id: str | None = None,
        credential_builder: Callable[..., Any] | None = None,
    ) -> str:
        """Return an access token for *tenant_id* / *scope*, using the cache.

        On a cache hit the cached token string is returned immediately.
        On a miss a fresh ``WorkloadIdentityCredential`` is built via
        :func:`build_tenant_credential`, ``get_token(scope)`` is called, and
        the result is stored in the cache before being returned.

        Args:
            tenant_id: The target customer / resource tenant.
            scope: The OAuth2 scope to request (e.g.
                ``"https://graph.microsoft.com/.default"``).
            app_client_id: Passed through to :func:`build_tenant_credential`.

        Returns:
            The raw token string (``AccessToken.token``).

        Raises:
            ValueError: If no client ID can be resolved.
            ImportError: If ``azure-identity`` is not installed.
        """
        from vibey.infrastructure.bootstrap.repositories.token_cache import TokenCache

        cached = TokenCache.get_cached_token(tenant_id, scope)
        if cached is not None:
            Counters.bump_counter("identity.token_cache.hit")
            return cached

        Counters.bump_counter("identity.token_cache.miss")
        cred = (credential_builder or Identity.build_tenant_credential)(
            tenant_id,
            app_client_id=app_client_id,
        )
        access_token = cred.get_token(scope)
        token_str: str = access_token.token
        expires_at: float = float(getattr(access_token, "expires_on", 0))
        TokenCache.cache_token(tenant_id, scope, token_str, expires_at)
        return token_str
