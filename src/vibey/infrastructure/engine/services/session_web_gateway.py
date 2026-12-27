# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The hub gateway behind `vibey mcp --scope web`: an engine session's own, web only (SP-LOOPS
Phase 6, Task 6; R3).

A claudeloop run reaches the hub's web tools through one MCP server in its capability snapshot,
`vibey-web`, which the worker adds when the run holds a web grant and which the scrubbed launcher
starts with exactly the grant's two names (`VIBEY_HUB_URL`, `VIBEY_WEB_TOKEN_FILE`). That server
is this gateway under the family's own stdio MCP server (`stdio_server.py`), given the hub's web
catalog alone (`WEB_TOOL_CATALOG`).

It is not the agent's gateway: it never reads the agent token, never starts a hub and holds
only `web`. Each call goes through the session's own client (`web/session_hub_client.py`), the
one `vibey search` uses, so the rules are that client's: loopback only, the token read from its
file on every call and never kept, sent once, refusals by kind, the token never in an error. A
call for any tool but `vibey_search` or `vibey_fetch`, a session with no web, and a person (no
session names at all) are refused before a client is built. Declared by
`interfaces/session_web_gateway_interface.py::SessionWebGatewayInterface`.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Final

from vibey.domain.engine.models.hub_call import HubCall
from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.models.session_web_state import SessionWebState
from vibey.domain.engine.services.session_principal import SessionPrincipal
from vibey.infrastructure.engine.contracts.hub_gateway_response import HubGatewayResponse
from vibey.infrastructure.engine.models.session_hub_error import SessionHubError
from vibey.infrastructure.engine.services.interfaces.session_hub_client_interface import (
    SessionHubClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.session_web_access_interface import (
    SessionWebAccessInterface,
)
from vibey.infrastructure.engine.services.interfaces.session_web_gateway_interface import (
    SessionWebGatewayInterface,
)
from vibey.infrastructure.engine.services.session_hub_client import SessionHubClient

type SessionHubFactory = Callable[[SessionWebAccessInterface], SessionHubClientInterface]


class SessionWebGateway(SessionWebGatewayInterface):
    """Declared by `interfaces/session_web_gateway_interface.py::SessionWebGatewayInterface`."""

    WEB_ACTS: Final[Mapping[str, str]] = {
        "vibey_search": "search the web",
        "vibey_fetch": "fetch a web page",
    }

    """The only two tools this gateway sends, and how a refusal names each."""

    NOT_A_SESSION: Final = (
        "vibey mcp --scope web serves only an engine session given its web grant "
        f"({SessionWebState.HUB_URL_VARIABLE} and {SessionWebState.TOKEN_FILE_VARIABLE}); this process was given neither"
    )

    def __init__(
        self,
        access: SessionWebAccessInterface,
        *,
        hub: SessionHubFactory = SessionHubClient.for_access,
    ) -> None:
        self._access = access
        self._hub = hub

    def agent_scopes(self) -> frozenset[HubScope]:
        return SessionPrincipal.SESSION_SCOPES

    def call(self, call: HubCall) -> HubGatewayResponse:
        what = SessionWebGateway.WEB_ACTS.get(call.tool)
        if what is None:
            raise SessionHubError(
                f"this session's web connector sends only vibey_search and vibey_fetch, never "
                f"{call.tool}",
                kind="refused",
            )
        if self._access.mode != "hub":
            raise SessionHubError(
                self._access.reason or SessionWebGateway.NOT_A_SESSION, kind="unconfigured"
            )
        document = self._hub(self._access).send(call, what)
        return HubGatewayResponse(
            status_code=200, text=json.dumps(document, ensure_ascii=False), ok=True
        )

    def reach(self, call: HubCall) -> HubGatewayResponse:
        return self.call(call)
