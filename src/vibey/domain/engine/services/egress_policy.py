# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import ipaddress
from collections.abc import Iterable
from dataclasses import dataclass

from vibey.domain.engine.models.egress import Egress
from vibey.domain.engine.models.egress_rule_error import EgressRuleError
from vibey.domain.engine.services.interfaces.egress_policy_interface import EgressPolicyInterface


@dataclass(frozen=True, slots=True)
class EgressPolicy(EgressPolicyInterface):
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
        if len(name) > Egress._MAX_NAME or not all(Egress._LABEL.match(label) for label in labels):
            raise EgressRuleError(f"{entry!r}: not a valid host name")
        if wildcard and len(labels) < 2:
            raise EgressRuleError(f"{entry!r}: a wildcard needs a domain below the top level")
