# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from dataclasses import dataclass
from datetime import date
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class DumpRelease:
    """One published dump of a corpus: which corpus, the day it was dumped, its digest.

    The corpus name is a slug, so it can be a measured subject and be found in the ledger
    by its exact text. Nothing here names a source, a licence or a place to put it.
    """

    MAX_CORPUS_CHARS: ClassVar[int] = 64
    SLUG_CHARS: ClassVar[frozenset[str]] = frozenset("abcdefghijklmnopqrstuvwxyz0123456789._-")

    corpus: str
    dumped_on: date
    digest: str

    def __post_init__(self) -> None:
        if not 0 < len(self.corpus) <= self.MAX_CORPUS_CHARS or not (
            set(self.corpus) <= self.SLUG_CHARS
        ):
            raise ValueError(
                f"a corpus name is 1 to {self.MAX_CORPUS_CHARS} of a-z, 0-9, '.', '_' and '-'"
            )
        if not self.digest.strip():
            raise ValueError("a dump release needs a digest")
