# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The egress allow-list for container isolation (`[isolation] egress`, M9).

A container started at `container` isolation has no network. A project that needs a few
destinations -- a model provider's API, a package index -- names them, and *only* those are
reachable. This module is the pure half: what an entry may say, read once when the file is
loaded. The enforcement is not here and is not new: it is the runner's egress gate
(`vibey_gh/templates/runner/egress/egress_gate.py`, ADR-0083), started with
`EGRESS_MODEL_GATE=off` on an `--internal` Docker network that a `container` job joins
(`ContainerConfig.egress_proxy`, which `OciContainerExecutor` refuses to run without). The gate
reads the list as `EGRESS_ALLOW`, so the entries here are exactly its host patterns.

Deny by default, and an entry that could widen the list past what its author meant is refused
when the file is read, not guessed at later:

- `host` is an exact name; `*.suffix` is every name *below* `suffix`, never `suffix` itself.
- Only HTTPS (port 443) is ever meant; the gate tunnels nothing else, so a port is refused.
- An IP address is never an entry. A literal would bypass the name check and could name a
  private or metadata address; the gate resolves a name and refuses one that points at a
  non-public address.
- `*` alone, a wildcard on a top-level domain (`*.com`), a scheme, a path, a credential, a
  comma (the gate's separator) and a port are refused.

The reason this is a separate reading and not the gate's own: the gate is a standalone
standard-library script that takes its list from an environment variable and keeps every
pattern it is given. Refusing a bad list belongs where the file is read.
"""

import ipaddress
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Final

_LABEL: Final = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")
_MAX_NAME: Final = 253


class EgressRuleError(ValueError):
    """An `[isolation] egress` entry that cannot be read as a destination."""


@dataclass(frozen=True, slots=True)
class EgressPolicy:
    """The host patterns a container may reach, lower-cased and in the order written."""

    hosts: tuple[str, ...] = ()

    @classmethod
    def parse(cls, entries: Iterable[object]) -> "EgressPolicy":
        """Read every entry, or refuse the whole list naming the first bad one."""
        return cls(tuple(cls._host(entry) for entry in entries))

    @property
    def allow_list(self) -> str:
        """The list as the gate reads it (`EGRESS_ALLOW`)."""
        return ",".join(self.hosts)

    @classmethod
    def _host(cls, entry: object) -> str:
        if not isinstance(entry, str):
            raise EgressRuleError(f"{entry!r}: an egress entry is a string")
        text = entry.strip().lower()
        if not text or any(mark in text for mark in ("://", "/", "@", " ", "?", "#", ",", ":")):
            raise EgressRuleError(
                f"{entry!r}: use a bare host name; only HTTPS (443) is ever allowed, so no port"
            )
        name = text[2:] if text.startswith("*.") else text
        cls._check_name(entry, name, wildcard=name != text)
        return text

    @staticmethod
    def _check_name(entry: str, name: str, *, wildcard: bool) -> None:
        try:
            ipaddress.ip_address(name)
        except ValueError:
            pass
        else:
            raise EgressRuleError(f"{entry!r}: an IP address is never allowed, name the host")
        labels = name.split(".")
        if len(name) > _MAX_NAME or not all(_LABEL.match(label) for label in labels):
            raise EgressRuleError(f"{entry!r}: not a valid host name")
        if wildcard and len(labels) < 2:
            raise EgressRuleError(f"{entry!r}: a wildcard needs a domain below the top level")
