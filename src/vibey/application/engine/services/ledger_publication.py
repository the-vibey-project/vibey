# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from typing import TYPE_CHECKING, Final

from vibey.application.engine.services.interfaces.ledger_publication_interface import (
    LedgerPublicationInterface,
)

if TYPE_CHECKING:
    from vibey.application.engine.services.search_tokenizer import SearchTokenizer


class LedgerPublication(LedgerPublicationInterface):
    """Publishing a ledger: the shard a repository holds, and the static site built from it.

    Sub-doctrine 7.a: the ledger always has a way for anyone to search it -- the full
    public ledger where a deployment holds it, or the shard the repository holds. This
    module is the second of those, in two steps split where the database stops being
    needed:

    1. **Export** (`LedgerExporter`) reads one project's whole ledger, derives the
       ledger's own hash chain over every event -- the withheld ones included -- runs
       every event through the publication policy (`domain/publication_policy.py`), and
       hands a `LedgerShard` to a `LedgerShardStore`: a header saying what the shard is,
       where it came from and everything the policy withheld, then the published records.
    2. **Site** (`LedgerSiteBuilder`) reads a shard, checks it, and plans the static JSON
       surface: one document per record, a search index, and a manifest. It needs no
       database, so it runs wherever the shard is -- a docs build, a CI job, a laptop.

    The chain head in a shard is the ledger's, not the shard's: the link at the ledger's
    last seq, computed over every stored field of every event before the policy ran. Anyone
    holding the full ledger -- the operator, an archival node (vibey#114) -- checks a
    published shard against their own by recomputing it. The published records carry the
    digest of what was published instead, so a public reader checks each record against its
    digest and the whole shard against `digest_range`.
    """

    SHARD_FORMAT: Final = "vibey-ledger-shard/v1"

    """The shard format this build writes and reads."""

    SITE_FORMAT: Final = "vibey-ledger-site/v1"

    """The format of every document the site build writes."""

    UNTIERED: Final = "standard (untiered)"

    """The storage tier every event comes from until vibey#114 introduces tiers. Stated
rather than omitted, so a reader never has to guess which tier served a result."""

    DEFAULT_RECORDS_DIR: Final = "records"

    DEFAULT_INDEX_NAME: Final = "index.json"

    DEFAULT_MANIFEST_NAME: Final = "manifest.json"

    DEFAULT_MIN_TOKEN_LENGTH: Final = 2

    """Shorter words (`a`, `i`, single digits) match nearly everything and find nothing."""

    _WORD: Final = re.compile(r"\w+")

    @classmethod
    @functools.cache
    def search_tokenizer(cls) -> SearchTokenizer:
        from vibey.application.engine.services.search_tokenizer import SearchTokenizer

        return SearchTokenizer()

    """The default tokenizer. Annotated with the interface so `mypy --strict` checks the
class against its declared seam."""
