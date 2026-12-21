# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Forgejo forge transport: direct HTTP calls to the Forgejo/Gitea REST API.

This transport implements `vibey.infrastructure.gh.services.interfaces.forge_transport_interface`. It uses
`urllib.request` to maintain zero runtime dependencies. Authentication is handled
via a private token passed in the `Authorization: token <token>` header.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
    WorkingDirectory,
)
from vibey.infrastructure.gh.services.interfaces.forgejo_transport_interface import (
    ForgejoTransportInterface,
)


@dataclass(frozen=True)
class ForgejoTransport(ForgejoTransportInterface, ForgeTransportInterface):
    """Talks to Forgejo via HTTP.

    `host` is the Forgejo instance URL (e.g., 'forgejo.local').
    `token` is the private access token.
    """

    host: str = "forgejo.local"
    token: str = ""
    timeout: float = 30.0
    opener: Callable[..., Any] = field(default=urllib.request.urlopen, repr=False, compare=False)

    @property
    def executable(self) -> str:
        return "http (forgejo)"

    def run(
        self,
        args: Sequence[str],
        *,
        cwd: WorkingDirectory | None = None,
        stdin: str | None = None,
    ) -> tuple[bool, str]:
        return False, "ForgejoTransport.run is not implemented for direct API calls"

    def survey(
        self,
        args: Sequence[str],
        *,
        cwd: WorkingDirectory | None = None,
        stdin: str | None = None,
    ) -> tuple[list[Any] | dict[str, Any], str]:
        if not args:
            return [], "No API path provided"

        path = args[0]
        method = args[1].upper() if len(args) > 1 else "GET"
        body = args[2] if len(args) > 2 else ""
        data = body.encode("utf-8") if body else None
        url = f"https://{self.host}/api/v1/{path}"

        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", f"token {self.token}")
        if data is not None:
            req.add_header("Content-Type", "application/json")

        try:
            with self.opener(req, timeout=self.timeout) as resp:
                text = resp.read().decode("utf-8")
                if not text.strip():
                    return {}, ""
                value = json.loads(text)
                if isinstance(value, (list, dict)):
                    return value, ""
                return [], "Forgejo API returned JSON that is neither a list nor an object"
        except urllib.error.HTTPError as e:
            return [], f"Forgejo API error {e.code}: {e.reason}"
        except (OSError, TimeoutError, ValueError) as error:
            return [], f"Forgejo transport failure: {error!s}"
