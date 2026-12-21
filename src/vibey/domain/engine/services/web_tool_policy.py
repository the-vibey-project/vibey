# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import ipaddress
import unicodedata
from collections.abc import Sequence
from typing import TYPE_CHECKING, Literal
from urllib.parse import urljoin, urlsplit

from vibey.domain.engine.models.web_tool_refused import WebToolRefused
from vibey.domain.engine.services.interfaces.web_tool_policy_interface import WebToolPolicyInterface

if TYPE_CHECKING:
    from vibey.domain.engine.models.web_target import WebTarget
    from vibey.domain.engine.models.web_tool_settings import WebToolSettings

type WebTool = Literal["search", "fetch"]
type WebOutcome = Literal["ok", "failed", "refused"]


class WebToolPolicy(WebToolPolicyInterface):
    """Declared by `interfaces/web_tools_interface.py::WebToolPolicyInterface`."""

    def target(self, url: str, settings: WebToolSettings) -> WebTarget:
        from vibey.domain.engine.models.web_target import WebTarget
        from vibey.domain.engine.services.web_tools import WebTools

        if len(url) > WebTools.MAX_URL_CHARS:
            raise WebToolRefused(
                f"refused: the URL is longer than {WebTools.MAX_URL_CHARS} characters"
            )
        if any(c.isspace() or unicodedata.category(c) in {"Cc", "Cf"} for c in url):
            raise WebToolRefused("refused: the URL holds a space or a control character")
        try:
            parts = urlsplit(url)
        except ValueError:
            raise WebToolRefused("refused: only http and https URLs are fetched") from None
        scheme = parts.scheme.lower()
        if scheme not in WebTools._DEFAULT_PORTS or not parts.netloc:
            raise WebToolRefused("refused: only http and https URLs with a host are fetched")
        if "@" in parts.netloc:
            raise WebToolRefused("refused: a URL carrying a user name or password is not fetched")
        try:
            port = parts.port
        except ValueError:
            port = 0
        if port == 0 or (port is not None and not 1 <= port <= 65535):
            raise WebToolRefused("refused: the URL's port is not one from 1 to 65535")
        host = self._host(parts.hostname or "")
        problem = self.host_problem(host, settings)
        if problem is not None:
            raise WebToolRefused(f"refused: {problem}")
        path = parts.path or "/"
        return WebTarget(
            scheme=scheme,
            host=host,
            port=port if port is not None else WebTools._DEFAULT_PORTS[scheme],
            target=path + (f"?{parts.query}" if parts.query else ""),
        )

    def follow(self, current: WebTarget, location: str, settings: WebToolSettings) -> WebTarget:
        try:
            joined = urljoin(current.url, location)
        except ValueError as exc:
            # The page's server wrote the location: say why it is unreadable, never what it was.
            raise WebToolRefused(
                f"refused: the redirect's location could not be read ({type(exc).__name__})"
            ) from None
        landed = self.target(joined, settings)
        if current.scheme == "https" and landed.scheme == "http":
            raise WebToolRefused("refused: a redirect from https down to http")
        return landed

    def address_problem(self, address: str) -> str | None:
        from vibey.domain.engine.services.web_tools import WebTools

        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            return "not a public address"
        if isinstance(ip, ipaddress.IPv6Address):
            if ip.teredo is not None:
                return "not a public address (Teredo)"
            if any(ip in network for network in WebTools._NEVER_UNWRAPPED):
                return "not a public address (local-use NAT64 or 6to4)"
            embedded = ip.ipv4_mapped
            if embedded is None and ip in WebTools._NAT64:
                embedded = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
            if embedded is not None:
                return self.address_problem(str(embedded))
            if ip.is_site_local or ip.scope_id:
                return "not a public address"
        if (
            not ip.is_global
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_link_local
            or ip.is_loopback
            or ip.is_private
            or ip.is_unspecified
        ):
            return "not a public address"
        return None

    def host_problem(self, host: str, settings: WebToolSettings) -> str | None:
        from vibey.domain.engine.services.web_tools import WebTools

        if any(WebTools._covers(entry, host) for entry in settings.deny_hosts):
            return "the host is in [web] deny_hosts"
        if settings.allow_hosts is not None and not any(
            WebTools._covers(entry, host) for entry in settings.allow_hosts
        ):
            return "the host is not in [web] allow_hosts"
        return None

    def budget_wait(self, used: Sequence[float], *, now: float, per_hour: int) -> float | None:
        from vibey.domain.engine.services.web_tools import WebTools

        if per_hour <= 0:
            return WebTools.HOUR_SECONDS
        window = sorted(t for t in used if now - t < WebTools.HOUR_SECONDS)
        if len(window) < per_hour:
            return None
        return max(0.0, window[len(window) - per_hour] + WebTools.HOUR_SECONDS - now)

    def audit(
        self,
        tool: WebTool,
        *,
        principal: str,
        outcome: WebOutcome,
        backend: str,
        hosts: Sequence[str] | None = None,
        reason: str | None = None,
    ) -> dict[str, object]:
        if tool not in ("search", "fetch") or outcome not in ("ok", "failed", "refused"):
            raise ValueError(f"no web audit record for {tool!r} with outcome {outcome!r}")
        if hosts is not None and tool != "fetch":
            raise ValueError("only a fetch names the hosts it reached; a search never does")
        record: dict[str, object] = {
            "tool": tool,
            "principal": principal,
            "outcome": outcome,
            "backend": backend,
        }
        if hosts is not None:
            record["hosts"] = list(hosts)
        if reason is not None:
            record["reason"] = reason
        return record

    def _host(self, raw: str) -> str:
        """The host as the fetch reaches it, or `WebToolRefused`: a public name or a canonical
        public address."""
        if ":" in raw:  # an IPv6 literal: urlsplit kept it from between the brackets
            problem = self.address_problem(raw)
            if problem is not None:
                raise WebToolRefused(f"refused: {problem}")
            return str(ipaddress.ip_address(raw))
        try:
            address = ipaddress.IPv4Address(raw)
        except ValueError:
            return self._name(raw)
        problem = self.address_problem(str(address))
        if problem is not None:
            raise WebToolRefused(f"refused: {problem}")
        return str(address)

    @staticmethod
    def _name(raw: str) -> str:
        from vibey.domain.engine.services.web_tools import WebTools

        name = raw.lower().rstrip(".")
        try:
            ascii_name = name.encode("idna").decode("ascii")
        except UnicodeError:
            raise WebToolRefused("refused: not a public host name") from None
        labels = ascii_name.split(".")
        if WebTools._NUMERIC.match(labels[-1]):
            raise WebToolRefused(
                "refused: an address written in a spelling other than the canonical one, or a "
                "name ending in a number"
            )
        if (
            not ascii_name
            or len(ascii_name) > 253
            or not all(WebTools._LABEL.match(x) for x in labels)
        ):
            raise WebToolRefused("refused: not a public host name")
        if (
            len(labels) < 2
            or ascii_name in WebTools.LOCAL_NAMES
            or ascii_name.endswith(WebTools.LOCAL_SUFFIXES)
        ):
            raise WebToolRefused(
                "refused: not a public host name (local, internal and metadata names are never "
                "fetched)"
            )
        return ascii_name
