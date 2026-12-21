# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which marketplace sources vibey fetches, and how: its pure half (SP-LOOPS Task 7).

`vibey loops marketplace add NAME SOURCE` records a source and `marketplace update` fetches it.
git reads far more than URLs as a place to fetch from -- `ext::<command>` runs a command, any
`<helper>::<address>` starts a transport helper, `file://` and a bare path read a repository on
this computer, and an argument that starts with `-` is an option -- so a source is classified here,
against an allowlist, before anything is written or run:

- **git**, over one of two protocols: an `https://` URL with a host and no credentials (a token in
  the URL would be written into `vibey.toml`), or ssh -- an `ssh://` URL with a host (a plain user
  name is fine: letters, digits, `.`, `_`, `-`, starting with a letter or digit, never
  %-encoded; a password is not) or the scp-like `user@host:path`. Infrastructure hands git only
  these, after `--`, with `protocol.allow=never` and these two allowed. `git://` is refused like
  `http://`: both are plaintext with no integrity, so an on-path attacker could serve any tree.
- **local**: an absolute folder path. It is copied without git, so git never reads a local
  repository. A relative path is refused: it would be read from the folder vibey runs in, which
  may be a project's.

Everything else -- `file://`, `http://`, `git://`, a `<helper>::`, a relative or `~` path, a leading `-`, a host
that is not a plain name or address, whitespace, control characters -- is a
`MarketplaceSourceError` naming why (a `::` is refused where git would read it as a helper: right
after the leading scheme characters, so an IPv6 host such as `https://[::1]/x` is still a URL). A
ref is held to a plain-name subset of
`git check-ref-format` (no `..`, `:`, `^`, `~`, `@{`, `//`, leading `-`, `+` or `/`, trailing
`/` or `.lock`), so it can never be read as an option or a refspec.

Pure: no I/O. Declared by `interfaces/marketplace_source_interface.py`.
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Literal

from vibey.domain.engine.services.interfaces.marketplace_source_interface import (
    MarketplaceSourceInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.marketplace_source_rule import MarketplaceSourceRule


@dataclass(frozen=True, slots=True)
class MarketplaceSource(MarketplaceSourceInterface):
    """A source as `classify` read it. A value type (ADR-0016 exempts it)."""

    SourceKind = Literal["git", "local"]

    SourceProtocol = Literal["https", "ssh", "local"]

    GIT_PROTOCOLS: ClassVar[tuple[SourceProtocol, ...]] = ("https", "ssh")

    """The only protocols git is allowed for a marketplace (its `protocol.<name>.allow`)."""

    REF_MAX_CHARS: ClassVar = 255

    _REF: ClassVar = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")

    _HELPER: ClassVar = re.compile(r"[A-Za-z0-9+.-]*::")

    """git's own test for a transport helper (`transport.c`): scheme characters, then `::`."""

    _COMMIT: ClassVar = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")

    _HOST: ClassVar = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?")

    _SCP: ClassVar = re.compile(
        r"(?P<user>[A-Za-z0-9._-]+)@(?P<host>[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?)"
        r":(?P<path>[A-Za-z0-9._~][^:]*)"
    )

    _USER: ClassVar = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

    """A user name in an `ssh://` URL: the shape `_SCP` holds a user to, so it can never be read as
an ssh option."""

    _SCHEMES: ClassVar[dict[str, SourceProtocol]] = {"https": "https", "ssh": "ssh"}

    REFUSED: ClassVar = (
        "is not a source vibey fetches: give an https:// or ssh:// URL, user@host:path, or an "
        "absolute folder path (file://, http://, git://, transport helpers and relative paths are "
        "refused)"
    )

    text: str
    kind: SourceKind
    protocol: SourceProtocol

    @classmethod
    @functools.cache
    def marketplace_source_rule(cls) -> MarketplaceSourceRule:
        from vibey.domain.engine.services.marketplace_source_rule import MarketplaceSourceRule

        return MarketplaceSourceRule()
