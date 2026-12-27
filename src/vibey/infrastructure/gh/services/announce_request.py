# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from vibey.infrastructure.gh.models.announce_records import AnnounceRecords
from vibey.infrastructure.gh.services.interfaces.announce_request_interface import (
    AnnounceRequestInterface,
)


@dataclass(frozen=True)
class AnnounceRequest(AnnounceRequestInterface):
    """What a deploy published: the channel, the branch it came from, and its commit."""

    channel: str
    branch: str
    sha: str
    repository: str
    server_url: str = "https://github.com"
    site_dir: Path = Path("channel-site")
    version: str = ""

    @staticmethod
    def refname(value: str) -> bool:
        """Whether git would accept `value` as a branch or tag name (12.c): `release/next`
        and `v/2.0.0` are names; a space, `..`, `:`, or a leading `-` or `/` is not."""
        return bool(
            value
            and not value.startswith(("-", "/", "."))
            and not value.endswith(("/", ".", ".lock"))
            and "/." not in value
            and ".lock/" not in value
            and value != "@"
            and not AnnounceRecords._REFNAME_FORBIDDEN.search(value)
        )

    def __post_init__(self) -> None:
        if not AnnounceRecords.HEX_SHA.fullmatch(self.sha):
            raise ValueError(f"announce: --sha must be a hex commit id, not {self.sha!r}")
        parts = self.repository.split("/")
        if len(parts) != 2 or not all(AnnounceRecords.PLAIN_REF.fullmatch(part) for part in parts):
            raise ValueError(f"announce: --repository must be owner/name: {self.repository!r}")
        if not AnnounceRecords.PLAIN_REF.fullmatch(self.channel):
            raise ValueError(f"announce: --channel is not a plain name: {self.channel!r}")
        if not self.refname(self.branch):
            raise ValueError(f"announce: --branch is not a git branch name: {self.branch!r}")
