# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.infrastructure.engine.services.html_safe_json import HtmlSafeJson
from vibey.infrastructure.engine.services.interfaces.static_export_interface import (
    StaticExportInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.shard_header_codec import ShardHeaderCodec


class StaticExport(StaticExportInterface):
    """The published ledger on disk: the shard file, and the static site written from it.

    **The shard** (`JsonlShardStore`) is one JSON Lines file a repository commits --
    sub-doctrine 7.a's "the shard the repository holds". Its first line is the header,
    ``{"shard": {...}}``: the format, the project, how much of the ledger it covers, the
    ledger's chain head, the policy's fingerprint, and every count of what the policy
    withheld. Every later line is one published record in the handoff ledger's format
    (`full_ledger_writer.LedgerLines`), in seq order. The same ledger and the same policy
    always write the same bytes -- nothing in the file depends on when it was written --
    so re-exporting an unchanged ledger is not a diff.

    **The site** (`StaticSiteWriter`) writes the documents a `LedgerSitePlan` lays out,
    each through `HtmlSafeJson`: sorted keys, ASCII only, and `<`, `>` and `&` escaped
    inside strings, so a payload that says ``<script>`` is served as data and stays data
    even when a page inlines the JSON. In every subdirectory the plan writes into, `.json`
    files the plan does not contain are removed, so a record that left the shard leaves
    the site; files at the top of the site directory are never touched.
    """

    DEFAULT_HEADER_KEY: Final = "shard"

    """The one key of a shard's first line. No record carries it, so the header can
never be mistaken for a record or a record for the header."""

    _TRIM_FIELDS: Final = ("fields", "paths", "emails", "credentials")

    @classmethod
    @functools.cache
    def shard_headers(cls) -> ShardHeaderCodec:
        from vibey.infrastructure.engine.services.shard_header_codec import ShardHeaderCodec

        return ShardHeaderCodec()

    """The header codec. Annotated with the interface so `mypy --strict` checks the
class against its declared seam; stateless, so one instance serves."""

    @classmethod
    @functools.cache
    def html_safe_json(cls) -> HtmlSafeJson:
        return HtmlSafeJson()

    """The encoder every site document goes through. Annotated with the interface so
`mypy --strict` checks the class against its declared seam."""
