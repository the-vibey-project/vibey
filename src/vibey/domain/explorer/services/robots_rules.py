# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The robots.txt rules that apply to one agent, matched as RFC 9309 says.

Written here because the standard library's `urllib.robotparser` cannot do it on the Python
versions this package supports (10.e, a capability gap): it takes the first matching rule
instead of the longest, and reads `*` and `$` as ordinary characters, so it lets a fetcher
into paths a site refused. Matching is by substring search, never a regular expression built
from the site's text.
"""

from __future__ import annotations

import re
import string
import urllib.parse

from vibey.domain.explorer.services.interfaces.robots_rules_interface import (
    RobotsRulesInterface,
)


class RobotsRules(RobotsRulesInterface):
    """The `(allow, pattern)` rules of the group that applies."""

    UNRESERVED = frozenset(string.ascii_letters + string.digits + "-._~")

    def __init__(self, rules: tuple[tuple[bool, str], ...] = ()) -> None:
        self._rules = rules

    @classmethod
    def disallow_all(cls) -> RobotsRules:
        return cls(((False, "/"),))

    @classmethod
    def from_text(cls, text: str, user_agent: str) -> RobotsRules:
        """The rules `text` gives the product token of `user_agent`, else those for `*`."""
        groups: dict[str, list[tuple[bool, str]]] = {}
        agents: list[str] = []
        ruled = False
        for line in text.splitlines():
            key, colon, value = line.split("#", 1)[0].partition(":")
            key, value = key.strip().lower(), value.strip()
            if not colon:
                continue
            if key == "user-agent":
                if ruled:
                    agents, ruled = [], False
                agents.append(value.lower())
                groups.setdefault(value.lower(), [])
            elif key in ("allow", "disallow"):
                ruled = True
                for agent in agents if value else ():
                    groups[agent].append((key == "allow", cls._normal(value)))
        token = re.match(r"[A-Za-z_-]*", user_agent)
        own = token.group().lower() if token else ""
        return cls(tuple(groups.get(own, groups.get("*", []))))

    def allowed(self, path: str) -> bool:
        """The longest matching pattern decides, a tie allows, and no match allows."""
        asked = self._normal(path)
        if asked == "/robots.txt":
            return True
        matches = [
            (len(pattern), allow) for allow, pattern in self._rules if self._matches(pattern, asked)
        ]
        return max(matches)[1] if matches else True

    @classmethod
    def _normal(cls, text: str) -> str:
        """`text` with one spelling for each percent-encoded octet."""

        def octet(found: re.Match[str]) -> str:
            char = chr(int(found.group(1), 16))
            return char if char in cls.UNRESERVED else found.group().upper()

        quoted = urllib.parse.quote(text, safe=string.punctuation)
        return re.sub(r"%([0-9A-Fa-f]{2})", octet, quoted)

    @staticmethod
    def _matches(pattern: str, path: str) -> bool:
        anchored = pattern.endswith("$")
        first, *rest = pattern.removesuffix("$").split("*")
        if not path.startswith(first):
            return False
        if not rest:
            return not anchored or path == first
        at = len(first)
        for piece in rest[:-1]:
            found = path.find(piece, at)
            if found < 0:
                return False
            at = found + len(piece)
        last = rest[-1]
        if anchored:
            return path.endswith(last) and len(path) - len(last) >= at
        return path.find(last, at) >= 0
