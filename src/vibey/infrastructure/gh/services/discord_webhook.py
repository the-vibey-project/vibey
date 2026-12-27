# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import http.client
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Mapping
from typing import Any

from vibey.infrastructure.gh.services.interfaces.discord_webhook_interface import (
    DiscordWebhookInterface,
)
from vibey.infrastructure.gh.services.interfaces.webhook_poster_interface import (
    WebhookPosterInterface,
)


class DiscordWebhook(DiscordWebhookInterface, WebhookPosterInterface):
    """Implements `WebhookPosterInterface` for a Discord webhook, with the stdlib client."""

    def __init__(self, *, timeout: float = 30.0) -> None:
        self._timeout = timeout

    @staticmethod
    def redact(text: str, url: str) -> str:
        """`text` with the webhook, and any other URL, removed: the URL IS the credential.

        Removed whole, then by its path, its path quoted, and each long piece of it, because
        a client error quotes whichever of those it choked on (http.client names the PATH
        when it holds a space), and GitHub's log masking only matches the secret's full
        value, never a fragment of it.
        """
        if url:
            pieces = [url]
            try:
                path = urllib.parse.urlsplit(url).path
            except ValueError:
                path = ""
            if len(path) > 1:
                pieces += [path, urllib.parse.quote(path)]
                # Each long segment of the path on its own: the id and the token.
                pieces += [
                    part
                    for part in re.split(r"[/\s?#&=]", path)
                    if len(part) >= 6 and part not in ("webhooks", "<webhook>")
                ]
            for piece in sorted(pieces, key=len, reverse=True):
                text = text.replace(piece, "<webhook>")
        text = re.sub(r"/api/webhooks/\S+", "/api/webhooks/<webhook>", text)
        return re.sub(r"[A-Za-z][A-Za-z0-9+.-]*://\S+", "<url>", text)

    def post(self, url: str, payload: Mapping[str, Any]) -> tuple[bool, str]:
        if not url.startswith(("https://", "http://")):
            return False, "the webhook is not an http(s) URL"
        try:
            request = urllib.request.Request(
                url,
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json", "User-Agent": "vibey-gh announce"},
                method="POST",
            )
            # The scheme is checked just above: http(s) only, never file: or a custom one.
            with urllib.request.urlopen(request, timeout=self._timeout) as response:  # nosec B310
                return True, f"HTTP {response.status}"
        except urllib.error.HTTPError as exc:
            return False, f"HTTP {exc.code}"
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
            # `http.client.InvalidURL` (a space or control character inside the secret) is an
            # HTTPException, not a URLError: uncaught, its traceback printed the webhook's path.
            return False, self.redact(f"{type(exc).__name__}: {exc}", url)
