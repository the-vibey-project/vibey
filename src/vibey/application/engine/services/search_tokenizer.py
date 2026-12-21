# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.application.engine.services.interfaces.search_tokenizer_interface import (
    SearchTokenizerInterface,
)
from vibey.application.engine.services.ledger_publication import LedgerPublication


class SearchTokenizer(SearchTokenizerInterface):
    """The words a client-side search can match in a payload: lower-cased runs of
    letters, digits and underscores from every string and number, each once, sorted
    so the same payload always indexes the same way."""

    def __init__(self, *, min_length: int = LedgerPublication.DEFAULT_MIN_TOKEN_LENGTH) -> None:
        self._min_length = min_length

    def tokens(self, payload: Mapping[str, object]) -> tuple[str, ...]:
        return tuple(sorted(self._words(payload)))

    def _words(self, value: object) -> set[str]:
        if value is None or isinstance(value, bool):
            return set()
        if isinstance(value, Mapping):
            return set().union(*(self._words(item) for item in value.values()))
        if isinstance(value, list | tuple):
            return set().union(*(self._words(item) for item in value))
        return {
            word
            for word in LedgerPublication._WORD.findall(str(value).lower())
            if len(word) >= self._min_length
        }
