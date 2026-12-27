# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Read a MediaWiki XML export (the dump format Wikimedia publishes), one article at a time.

A dump is untrusted data. It is refused if it declares a DTD or an entity, so no expansion
attack reaches the parser; MediaWiki exports declare neither.
"""

from __future__ import annotations

import bz2
import urllib.parse
from collections.abc import Iterator
from pathlib import Path
from typing import Final
from xml.etree import ElementTree  # nosec B405 -- DTDs and entities are refused before parsing

from vibey.domain.engine.models.corpus_article import CorpusArticle
from vibey.domain.engine.models.corpus_terms import CorpusTerms
from vibey.domain.engine.services.interfaces.wikitext_interface import WikitextInterface
from vibey.domain.engine.services.wikitext import Wikitext
from vibey.infrastructure.engine.services.interfaces.mediawiki_dump_reader_interface import (
    MediawikiDumpReaderInterface,
)
from vibey.infrastructure.engine.services.refusing_xml_stream import RefusingXmlStream


class MediawikiDumpReader(MediawikiDumpReaderInterface):
    """Declared by `MediawikiDumpReaderInterface`. `.bz2` dumps are read without unpacking."""

    _ARTICLE_NAMESPACE: Final = "0"

    def __init__(self, wikitext: WikitextInterface | None = None) -> None:
        self._wikitext = wikitext or Wikitext()

    def articles(self, dump: Path, terms: CorpusTerms) -> Iterator[CorpusArticle]:
        with bz2.open(dump, "rb") if dump.suffix == ".bz2" else dump.open("rb") as raw:
            stream = RefusingXmlStream(raw)
            try:
                yield from self._pages(stream, terms)
            except ElementTree.ParseError as error:
                raise ValueError(f"{dump.name} is not a MediaWiki XML export: {error}") from error

    def _pages(self, stream: RefusingXmlStream, terms: CorpusTerms) -> Iterator[CorpusArticle]:
        base = ""
        root: ElementTree.Element | None = None
        events = ElementTree.iterparse(stream, events=("start", "end"))  # nosec B314
        for event, element in events:
            if root is None:
                root = element
            if event == "start":
                continue
            name = element.tag.rpartition("}")[2]
            if name == "base":
                base = self._site(element.text or "", terms)
            elif name == "page":
                article = self._article(element, base)
                root.clear()
                if article is not None:
                    yield article

    def _site(self, main_page: str, terms: CorpusTerms) -> str:
        """The site the dump came from: its attribution terms apply only to that source."""
        parts = urllib.parse.urlsplit(main_page)
        host = parts.hostname or ""
        if parts.scheme != "https" or not host.endswith(terms.host_suffix):
            raise ValueError(f"dump is not from {terms.source.value}: its base is {main_page!r}")
        return f"https://{host}"

    def _article(self, page: ElementTree.Element, base: str) -> CorpusArticle | None:
        if not base:
            raise ValueError("dump names no <siteinfo><base>, so no page can be cited")
        if page.findtext("{*}ns") != self._ARTICLE_NAMESPACE:
            return None
        if page.find("{*}redirect") is not None:
            return None
        title = page.findtext("{*}title") or ""
        article_id = page.findtext("{*}id") or ""
        revision = page.find("{*}revision")
        if revision is None:
            return None
        revision_id = revision.findtext("{*}id") or ""
        revision_date = revision.findtext("{*}timestamp") or ""
        text = self._wikitext.plain(revision.findtext("{*}text") or "")
        if not (title and article_id and revision_id and revision_date and text):
            return None
        query = urllib.parse.urlencode({"title": title.replace(" ", "_"), "oldid": revision_id})
        return CorpusArticle(
            article_id=article_id,
            revision_id=revision_id,
            revision_date=revision_date,
            title=title,
            url=f"{base}/w/index.php?{query}",
            text=text,
        )
