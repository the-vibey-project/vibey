# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import ipaddress
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from vibey.capabilities.runners.models.bundle_error import BundleError
from vibey.capabilities.runners.services.bundle_spec import BundleSpec
from vibey.domain.engine.models.marketplace_source_error import MarketplaceSourceError
from vibey.domain.engine.services.interfaces.marketplace_source_rule_interface import (
    MarketplaceSourceRuleInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.marketplace_source import MarketplaceSource


class MarketplaceSourceRule(MarketplaceSourceRuleInterface):
    """Declared by `interfaces/marketplace_source_interface.py::MarketplaceSourceRuleInterface`."""

    def classify(self, source: str) -> MarketplaceSource:
        from vibey.domain.engine.services.marketplace_source import MarketplaceSource

        try:
            text = BundleSpec.option_safe_text(source, "source")
        except BundleError as exc:
            raise MarketplaceSourceError(str(exc)) from exc
        if MarketplaceSource._HELPER.match(text):
            raise MarketplaceSourceError(
                f"source {text!r} names a git transport helper (`<helper>::`), which can run a "
                "command; it is refused"
            )
        if any(char.isspace() for char in text):
            raise MarketplaceSourceError(f"source {text!r} {MarketplaceSource.REFUSED}")
        if text.startswith("/"):
            if ".." in text.split("/"):
                raise MarketplaceSourceError(f"source {text!r} must not hold '..'")
            return MarketplaceSource(text, "local", "local")
        scheme, separator, _ = text.partition("://")
        if separator and scheme in MarketplaceSource._SCHEMES:
            return MarketplaceSource(
                text, "git", self._url(text, MarketplaceSource._SCHEMES[scheme])
            )
        if not separator and MarketplaceSource._SCP.fullmatch(text):
            return MarketplaceSource(text, "git", "ssh")
        raise MarketplaceSourceError(f"source {text!r} {MarketplaceSource.REFUSED}")

    def check_ref(self, ref: str) -> str:
        from vibey.domain.engine.services.marketplace_source import MarketplaceSource

        why = (
            f"the ref {ref!r} must be a plain branch, tag or commit name: letters, digits, '.', "
            f"'_', '-' and '/', starting with a letter or digit, at most {MarketplaceSource.REF_MAX_CHARS} "
            "characters, with no '..', '//', or trailing '/' or '.lock'"
        )
        if (
            len(ref) > MarketplaceSource.REF_MAX_CHARS
            or MarketplaceSource._REF.fullmatch(ref) is None
            or ".." in ref
            or "//" in ref
            or ref.endswith(("/", ".lock"))
        ):
            raise MarketplaceSourceError(why)
        return ref

    def is_commit(self, ref: str) -> bool:
        from vibey.domain.engine.services.marketplace_source import MarketplaceSource

        return MarketplaceSource._COMMIT.fullmatch(ref) is not None

    @staticmethod
    def _url(
        text: str, protocol: MarketplaceSource.SourceProtocol
    ) -> MarketplaceSource.SourceProtocol:
        from vibey.domain.engine.services.marketplace_source import MarketplaceSource

        try:
            parts = urlsplit(text)
            host = parts.hostname
            user, password = parts.username, parts.password
            parts.port  # noqa: B018 - raises ValueError for a port that is not a number in range
        except ValueError as exc:
            raise MarketplaceSourceError(f"source {text!r} must be a URL with a host") from exc
        if not host or not MarketplaceSourceRule._plain_host(host):
            raise MarketplaceSourceError(f"source {text!r} must be a URL with a host")
        if password is not None or (protocol == "https" and user is not None):
            raise MarketplaceSourceError(
                f"source {text!r} must not carry credentials (they would be written into "
                "vibey.toml); use ssh with your agent, or a URL without them"
            )
        userinfo = parts.netloc.rpartition("@")[0]
        if user is not None and ("%" in userinfo or not MarketplaceSource._USER.fullmatch(user)):
            raise MarketplaceSourceError(
                f"source {text!r} must name a plain user: letters, digits, '.', '_' and '-', "
                "starting with a letter or digit, never %-encoded"
            )
        return protocol

    @staticmethod
    def _plain_host(host: str) -> bool:
        from vibey.domain.engine.services.marketplace_source import MarketplaceSource

        if MarketplaceSource._HOST.fullmatch(host):
            return True
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            return False
        return True
