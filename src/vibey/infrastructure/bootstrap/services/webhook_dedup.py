# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Microsoft-Graph-style webhook authentication helpers.

Three primitives that compose into a full webhook handler:

- :class:`WebhookDedup`: in-process dedup for replayed notifications
  (Graph retries on 5xx, network glitches, subscription renewal mismatches).
- :func:`verify_webhook_client_state`: constant-time clientState check.
- :func:`validation_token_handshake`: the subscription-creation handshake.

:func:`install_graph_webhook_route` wires the four into a FastAPI route with
the right ordering: validation token → rate limit → JSON parse → per-entry
clientState → dedup → background dispatch → 202 Accepted.

Note: FastAPI resolves type hints at route-registration time via
``typing.get_type_hints``; stringified annotations (this module uses
``from __future__ import annotations``) referring to lazily-imported names
(``Request``, ``BackgroundTasks``) can't be resolved outside the function's
closure, and FastAPI then treats them as query parameters (422 errors). The
route handler's annotations are therefore set to the real classes below.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable
from typing import Any

from vibey.infrastructure.bootstrap.models.configuration_error import ConfigurationError
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.webhook_dedup_interface import (
    WebhookDedupInterface,
)
from vibey.infrastructure.bootstrap.services.security import Security


class WebhookDedup(WebhookDedupInterface):
    """In-process dedup keyed on caller-supplied tuples.

    Thread-safe (single ``threading.Lock``). Entries older than ``ttl_seconds``
    are GC'd on every check; total entries capped at ``max_entries``.
    """

    _logger = logging.getLogger(__name__)

    _DEFAULT_DEDUP_TTL_SECONDS = 600.0

    _DEFAULT_DEDUP_MAX_ENTRIES = 4096

    def __init__(
        self,
        *,
        ttl_seconds: float = _DEFAULT_DEDUP_TTL_SECONDS,
        max_entries: int = _DEFAULT_DEDUP_MAX_ENTRIES,
    ) -> None:
        self._ttl = float(ttl_seconds)
        self._max_entries = int(max_entries)
        self._seen: dict[tuple[str, ...], float] = {}
        self._lock = threading.Lock()

    def already_seen(self, key: tuple[str, ...]) -> bool:
        now = time.monotonic()
        cutoff = now - self._ttl
        with self._lock:
            # GC stale entries
            stale = [k for k, ts in self._seen.items() if ts < cutoff]
            for k in stale:
                self._seen.pop(k, None)
            if key in self._seen:
                return True
            self._seen[key] = now
            if len(self._seen) > self._max_entries:
                # Evict oldest first
                ordered = sorted(self._seen.items(), key=lambda kv: kv[1])
                overflow = len(ordered) - self._max_entries
                for k, _ in ordered[:overflow]:
                    self._seen.pop(k, None)
        return False

    def reset(self) -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        if os.environ.get("AZURE_BOOTSTRAP_ALLOW_RESET") != "1":
            raise RuntimeError(
                "WebhookDedup.reset is test-only — set AZURE_BOOTSTRAP_ALLOW_RESET=1"
            )
        with self._lock:
            self._seen.clear()

    @staticmethod
    def verify_webhook_client_state(
        received_client_state: str | None,
        *,
        env_var: str = "GRAPH_WEBHOOK_CLIENT_STATE",
    ) -> bool:
        """Constant-time comparison of received clientState against the configured value.

        Raises :class:`ConfigurationError` when ``env_var`` is unset — the webhook
        endpoint MUST be configured before accepting any requests.
        """
        expected = os.environ.get(env_var, "").strip()
        if not expected:
            raise ConfigurationError(f"webhook clientState env var {env_var!r} is not configured")
        return Security.compare_secrets(received_client_state, expected)

    @staticmethod
    def validation_token_handshake(validation_token: str | None) -> str | None:
        """Graph subscription-validation handshake — echo the token, or None."""
        if validation_token is None or validation_token == "":
            return None
        return validation_token

    @staticmethod
    def install_graph_webhook_route(
        app: Any,
        path: str,
        *,
        background_handler: Callable[[str], None],
        rate_limit_bucket: Any | None = None,
        dedup: WebhookDedup | None = None,
        counter_namespace: str = "webhook",
    ) -> None:
        """Register a Graph-flavored webhook route on the FastAPI app.

        Pipeline order: validation token → rate limit → JSON parse → per-entry
        clientState → dedup → background dispatch → 202 Accepted.
        """
        try:
            from fastapi import (  # type: ignore[import-not-found]
                BackgroundTasks,
                Request,
                Response,
            )
            from fastapi.responses import PlainTextResponse  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "install_graph_webhook_route requires the fastapi dependencies: "
                "pip install 'vibey[bootstrap-all]'"
            ) from exc

        async def _webhook(  # type: ignore[no-untyped-def]
            request: Request,
            background_tasks: BackgroundTasks,
        ) -> Response:
            # 1. Validation-token handshake (subscription creation)
            token = WebhookDedup.validation_token_handshake(
                request.query_params.get("validationToken")
            )
            if token is not None:
                Counters.bump_counter(f"{counter_namespace}.validation_token_handshake")
                return PlainTextResponse(token, status_code=200)

            # 2. Rate limit
            if rate_limit_bucket is not None and not rate_limit_bucket.consume(1.0):
                Counters.bump_counter(f"{counter_namespace}.rate_limited")
                return Response(status_code=429)

            # 3. Parse JSON
            try:
                payload = await request.json()
            except Exception:
                return Response(status_code=400)

            # 4. Iterate `value` entries
            entries = payload.get("value", []) if isinstance(payload, dict) else []
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                received_state = entry.get("clientState")
                try:
                    ok = WebhookDedup.verify_webhook_client_state(received_state)
                except ConfigurationError:
                    # Endpoint unconfigured — refuse all entries; respond 401 no body.
                    Counters.bump_counter(f"{counter_namespace}.client_state_mismatch")
                    return Response(status_code=401)
                if not ok:
                    Counters.bump_counter(f"{counter_namespace}.client_state_mismatch")
                    return Response(status_code=401)

                resource_data = entry.get("resourceData") or {}
                subscription_id = entry.get("subscriptionId") or ""
                message_id = resource_data.get("id", "")
                if not message_id:
                    continue
                key = (str(subscription_id), str(message_id))
                if dedup is not None and dedup.already_seen(key):
                    WebhookDedup._logger.info(
                        "webhook duplicate suppressed",
                        extra={
                            "operation": "webhook.dedup_skipped",
                            "subscription_id": subscription_id,
                            "message_id": message_id,
                        },
                    )
                    Counters.bump_counter(f"{counter_namespace}.dedup_skipped")
                    continue
                Counters.bump_counter(f"{counter_namespace}.received")
                background_tasks.add_task(background_handler, message_id)

            return Response(status_code=202)

        _webhook.__annotations__ = {
            "request": Request,
            "background_tasks": BackgroundTasks,
            "return": Response,
        }
        # `app` is Any, so register by call: a decorator expression typed Any makes
        # the decorated function untyped under mypy --strict (untyped-decorator).
        app.post(path, include_in_schema=False)(_webhook)
