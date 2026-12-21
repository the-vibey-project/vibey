# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from vibey.domain.engine.models.acp_session_limit_reached import AcpSessionLimitReached
from vibey.domain.engine.models.gate_already_answered import GateAlreadyAnswered
from vibey.domain.engine.models.hub_forbidden import HubForbidden
from vibey.domain.engine.models.input_store_error import InputStoreError
from vibey.domain.engine.models.input_store_unavailable import InputStoreUnavailable
from vibey.domain.engine.models.invalid_actor_label import InvalidActorLabel
from vibey.domain.engine.models.invalid_answer import InvalidAnswer
from vibey.domain.engine.models.invalid_ledger_query import InvalidLedgerQuery
from vibey.domain.engine.models.invalid_session_cursor import InvalidSessionCursor
from vibey.domain.engine.models.lifecycle_conflict import LifecycleConflict
from vibey.domain.engine.models.lifecycle_failed import LifecycleFailed
from vibey.domain.engine.models.lifecycle_invalid import LifecycleInvalid
from vibey.domain.engine.models.lifecycle_unavailable import LifecycleUnavailable
from vibey.domain.engine.models.pairing_refused import PairingRefused
from vibey.domain.engine.models.priority_refused import PriorityRefused
from vibey.domain.engine.models.remote_command_refused import RemoteCommandRefused
from vibey.domain.engine.models.reorder_refused import ReorderRefused
from vibey.domain.engine.models.run_input_refused import RunInputRefused
from vibey.domain.engine.models.session_event_conflict import SessionEventConflict
from vibey.domain.engine.models.session_log_support import SessionLogSupport
from vibey.domain.engine.models.unknown_gate import UnknownGate
from vibey.domain.engine.models.unknown_lane import UnknownLane
from vibey.domain.engine.models.unknown_project import UnknownProject
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.models.web_budget_exhausted import WebBudgetExhausted
from vibey.domain.engine.models.web_tool_failed import WebToolFailed
from vibey.domain.engine.models.web_tool_refused import WebToolRefused
from vibey.domain.engine.models.web_tool_unavailable import WebToolUnavailable
from vibey.infrastructure.engine.controllers.interfaces.engine_app_interface import (
    EngineAppInterface,
)
from vibey.infrastructure.engine.models.gh_workflows_error import GhWorkflowsError

if TYPE_CHECKING:
    from vibey.infrastructure.engine.controllers.hub_app_factory import HubAppFactory


class EngineApp(EngineAppInterface):
    """The hub's HTTP surface: a FastAPI app over `HubServiceInterface` (ADR-0067).

    Built on `vibey_bootstrap` (the dogfood rule): its request-timing middleware, its token
    bucket as the rate limit, its metrics snapshot at `/api/metrics`, and its constant-time
    compare inside the authenticator. What this module adds is the web hardening a surface a
    browser can reach needs, applied to every request before any route runs:

    - **Host allowlist** (the DNS-rebinding defence): a request whose `Host` is not one the hub
      expects is refused with 421, whatever else it carries.
    - **No CORS at all.** No `Access-Control-Allow-*` header is ever sent, so a page on another
      origin cannot read a response; the web app is served from the hub's own origin.
    - **A strict CSP and friends** on every response: `default-src 'none'`, no framing, no
      referrer, `nosniff`, and `no-store` so nothing a response says is cached.
    - **Bounded bodies.** A body over `MAX_BODY_BYTES`, or one sent without a length, is
      refused (413/411) before it is read, so an unauthenticated caller cannot make the hub
      buffer an unbounded request.
    - **Authentication, then the rate limit.** Every `/api/v1` route except the OpenAPI
      document, and `/api/metrics`, names its principal first; a request that proves nothing
      gets 401 and learns nothing else. Each principal has its own token bucket, so a flood
      from one caller never starves another; failed attempts draw from a small bucket per
      client address. Authorisation is the service's: it checks scopes before it reads
      anything.

    The health probes and the OpenAPI document answer without a principal (the document is
    public: it is committed at `docs/reference/hub-api.json`); the probes say only "live" and
    "ready".

    Every route is versioned under `/api/v1`, and the OpenAPI 3.1 document is served at
    `/api/v1/openapi.json` and committed at `docs/reference/hub-api.json`; a test fails when
    the two differ.
    """

    MAX_BODY_BYTES: Final = 64 * 1024

    """The largest request body the hub reads. A gate answer is a few hundred bytes."""

    FAILED_BURST: Final = 10.0

    FAILED_PER_SECOND: Final = 0.5

    """The budget for requests that prove no principal, per client address."""

    HUB_API_VERSION: Final = "1"

    """The hub API's major version: the `v1` in every route, and the OpenAPI `info.version`."""

    MAX_SEARCH_LIMIT: Final = 500

    """The most ledger events one search returns."""

    LIVE_PAGE: Final = 200

    """The most events one live-feed message carries; a feed behind by more sends pages."""

    HEARTBEAT_SECONDS: Final = 25.0

    """How long a quiet feed waits before it says it is still there (and notices a client
that went away)."""

    LANE_POLL_SECONDS: Final = 1.0

    """How often a lane feed looks for new bytes."""

    POLICY_VIOLATION: Final = 1008

    """The WebSocket close code for a refused connection: it proves nothing, names a Host
or Origin this hub does not answer, or may not read what it asked for."""

    SECURITY_HEADERS: Final[Mapping[str, str]] = {
        "content-security-policy": (
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        ),
        "x-content-type-options": "nosniff",
        "x-frame-options": "DENY",
        "referrer-policy": "no-referrer",
        "cache-control": "no-store",
        "cross-origin-resource-policy": "same-origin",
        "cross-origin-opener-policy": "same-origin",
    }

    """Sent on every response, refusals included."""

    ERROR_STATUS: Final[tuple[tuple[type[VibeyError], int], ...]] = (
        (HubForbidden, 403),
        (PairingRefused, 403),
        (UnknownProject, 404),
        (UnknownGate, 404),
        (UnknownLane, 404),
        (GateAlreadyAnswered, 409),
        (SessionEventConflict, 409),
        (InvalidSessionCursor, 422),
        (AcpSessionLimitReached, 507),
        (PriorityRefused, 403),
        (ReorderRefused, 409),
        (InvalidAnswer, 422),
        (InvalidActorLabel, 422),
        (InvalidLedgerQuery, 422),
        (RemoteCommandRefused, 422),
        (GhWorkflowsError, 502),
        (LifecycleInvalid, 422),
        (LifecycleConflict, 409),
        (LifecycleUnavailable, 503),
        (LifecycleFailed, 502),
        (WebToolRefused, 422),
        (WebBudgetExhausted, 429),
        (WebToolFailed, 502),
        (WebToolUnavailable, 503),
        (RunInputRefused, 422),
        (InputStoreUnavailable, 503),
        (InputStoreError, 502),
    )

    """How each refusal the service raises reads over HTTP. The first match wins, so a
subclass comes before its base: `PriorityRefused` (the host's queue grant does not admit
the hub) is a 403, every other `ReorderRefused` a 409."""

    UNKNOWN_RUN: Final = "no such run"

    """What a device asking for a run it did not start is told: the same words whether or not
such a run exists, decided before the forge is asked (ADR-0085)."""

    REFUSED: Final[dict[int | str, dict[str, Any]]] = {
        401: {"description": "The request proves no principal."},
        411: {"description": "A body was sent without a Content-Length."},
        413: {"description": "The body is larger than the hub reads."},
        403: {"description": "The principal's scopes do not permit this."},
        421: {"description": "The Host header is not one this hub answers."},
        429: {"description": "Too many requests."},
    }

    SESSION_ID_PATTERN: Final = f"^{SessionLogSupport.SESSION_ID_SHAPE.pattern}$"

    CWD_PATTERN: Final = "^/"

    """A session's folder is an absolute path."""

    MAX_SEQ: Final = 2**63 - 1

    """The largest `seq` the database's `bigint` holds."""

    WEB_ROUTES: Final = f"/api/v{HUB_API_VERSION}/web/"

    """Where the hub's web tools answer (ADR-0102). A malformed body there is refused without the
values it carried: a query or a URL is never echoed back, not even in a 422."""

    SESSION_ROUTES: Final = frozenset({f"{WEB_ROUTES}search", f"{WEB_ROUTES}fetch"})

    """The only routes an engine session's own principal reaches (SP-LOOPS Phase 6): every other
route refuses it 403 before the route runs, whatever the route itself would check, and no live
feed ever opens for it."""

    INPUT_TEXT_MAX_CHARS: Final = 60_000

    """The most characters one pasted run input may carry over the hub, kept inside
`MAX_BODY_BYTES`; the person's `[inputs] max_item_bytes` may refuse it sooner."""

    @classmethod
    @functools.cache
    def hub_app(cls) -> HubAppFactory:
        from vibey.infrastructure.engine.controllers.hub_app_factory import HubAppFactory

        return HubAppFactory()

    """The factory `vibey serve` builds its app with."""
