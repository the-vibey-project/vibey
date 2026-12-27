# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The local corpus as one SQLite FTS5 file, built from a dump and read offline (ADR-0141).

Sub-doctrine 10.e: vibey-skills has an FTS5 index too, but it is built from `SKILL.md` trees
only and its packet selects skills and plugins; it has no article, revision or licence. That
capability gap is why this index is its own.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import re
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from datetime import date
from pathlib import Path
from typing import Final

from vibey.domain.engine.models.corpus_article import CorpusArticle
from vibey.domain.engine.models.corpus_packet import CorpusPacket
from vibey.domain.engine.models.corpus_passage import CorpusPassage
from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.dump_release import DumpRelease
from vibey.domain.engine.services.corpus_catalogue import CorpusCatalogue
from vibey.domain.engine.services.interfaces.corpus_catalogue_interface import (
    CorpusCatalogueInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.sqlite_corpus_index_interface import (
    SqliteCorpusIndexInterface,
)
from vibey.infrastructure.engine.services.disk_fit_check import DiskFitCheck
from vibey.infrastructure.engine.services.interfaces.disk_fit_check_interface import (
    DiskFitCheckInterface,
)
from vibey.infrastructure.engine.services.interfaces.mediawiki_dump_reader_interface import (
    MediawikiDumpReaderInterface,
)
from vibey.infrastructure.engine.services.mediawiki_dump_reader import MediawikiDumpReader


class SqliteCorpusIndex(SqliteCorpusIndexInterface):
    """Declared by `SqliteCorpusIndexInterface`. One file holds one source."""

    _PASSAGE_CHARS: Final = 1_200

    _QUERY_TERMS: Final = 32

    _WORD: Final = re.compile(r"\w{3,}")

    def __init__(
        self,
        path: Path,
        *,
        catalogue: CorpusCatalogueInterface | None = None,
        reader: MediawikiDumpReaderInterface | None = None,
        disk: DiskFitCheckInterface | None = None,
        nanoseconds: Callable[[], int] = time.perf_counter_ns,
    ) -> None:
        self._path = path
        self._catalogue = catalogue or CorpusCatalogue()
        self._reader = reader or MediawikiDumpReader()
        self._disk = disk or DiskFitCheck()
        self._nanoseconds = nanoseconds

    def build(self, dump: Path, *, source: CorpusSource, dump_date: str) -> int:
        """Replace the index with the dump's articles, atomically. Returns how many.

        Refused before anything is written when the index would not fit on disk (#1609).
        """
        terms = self._catalogue.terms(source)
        if not terms.copy_permitted:
            raise ValueError(terms.refusal)
        self._disk.require(dump.stat().st_size, self._path)
        digest = self.digest(dump)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        building = self._path.with_name(self._path.name + ".building")
        building.unlink(missing_ok=True)
        try:
            count = 0
            with closing(sqlite3.connect(building)) as connection, connection:
                connection.execute("CREATE TABLE meta (source TEXT, dump_date TEXT, digest TEXT)")
                connection.execute(
                    "INSERT INTO meta VALUES (?, ?, ?)", (source.value, dump_date, digest)
                )
                connection.execute(
                    "CREATE VIRTUAL TABLE passages USING fts5(article_id UNINDEXED, "
                    "revision_id UNINDEXED, revision_date UNINDEXED, url UNINDEXED, title, "
                    "text, tokenize='unicode61 remove_diacritics 2')"
                )
                for article in self._reader.articles(dump, terms):
                    connection.executemany(
                        "INSERT INTO passages VALUES (?, ?, ?, ?, ?, ?)",
                        [self._row(article, text) for text in self._split(article.text)],
                    )
                    count += 1
            if not count:
                raise ValueError(f"{dump.name} holds no article")
            os.replace(building, self._path)
        except sqlite3.Error as error:
            raise ValueError(f"cannot write corpus index {self._path.name}: {error}") from error
        finally:
            building.unlink(missing_ok=True)
        return count

    @staticmethod
    def digest(dump: Path) -> str:
        """What identifies a dump file's content."""
        with dump.open("rb") as stream:
            return f"sha256:{hashlib.file_digest(stream, 'sha256').hexdigest()}"

    def release(self, corpus: str) -> DumpRelease | None:
        """The dump the index was built from, or None when it holds none of `corpus`."""
        if not self._path.is_file():
            return None
        try:
            with closing(
                sqlite3.connect(f"{self._path.resolve().as_uri()}?mode=ro", uri=True)
            ) as connection:
                meta = self._meta(connection)
            source, dump_date, digest = meta["source"], meta["dump_date"], meta["digest"]
        except (sqlite3.Error, KeyError) as error:
            raise ValueError(f"unreadable corpus index {self._path.name}: {error}") from error
        if source != corpus:
            return None
        return DumpRelease(corpus, date.fromisoformat(dump_date), digest)

    def size_bytes(self) -> int:
        return self._path.stat().st_size

    async def packet(self, query: str, *, max_passages: int, budget_chars: int) -> CorpusPacket:
        return await asyncio.to_thread(self._search, query, max_passages, budget_chars)

    def _search(self, query: str, max_passages: int, budget_chars: int) -> CorpusPacket:
        started = self._nanoseconds()
        if not self._path.is_file():
            raise FileNotFoundError(f"no corpus index at {self._path}; run `vibey corpus build`")
        words = list(dict.fromkeys(self._WORD.findall(query.lower())))[: self._QUERY_TERMS]
        match = " OR ".join(f'"{word}"' for word in words)
        passages: list[CorpusPassage] = []
        try:
            with closing(
                sqlite3.connect(f"{self._path.resolve().as_uri()}?mode=ro", uri=True)
            ) as connection:
                meta = self._meta(connection)
                source, dump_date = meta["source"], meta["dump_date"]
                rows = (
                    connection.execute(
                        "SELECT article_id, revision_id, revision_date, url, title, text "
                        "FROM passages WHERE passages MATCH ? "
                        "ORDER BY bm25(passages, 0.0, 0.0, 0.0, 0.0, 5.0, 1.0), rowid",
                        (match,),
                    )
                    if match
                    else ()
                )
                seen: set[str] = set()
                left = budget_chars
                for article_id, revision_id, revision_date, url, title, text in rows:
                    if len(passages) == max_passages or left <= 0:
                        break
                    if article_id in seen:
                        continue
                    seen.add(article_id)
                    article = CorpusArticle(
                        article_id, revision_id, revision_date, title, url, text[:left]
                    )
                    passages.append(self._cite(CorpusSource(source), article))
                    left -= len(article.text)
        except sqlite3.Error as error:
            raise ValueError(f"unreadable corpus index {self._path.name}: {error}") from error
        return CorpusPacket(
            query_sha256=hashlib.sha256(query.encode()).hexdigest(),
            passages=tuple(passages),
            dump_date=dump_date,
            retrieval_latency_ns=self._nanoseconds() - started,
        )

    @staticmethod
    def _meta(connection: sqlite3.Connection) -> dict[str, str]:
        """What the index says of itself, by column. An index built before `digest` was
        recorded has no such key."""
        cursor = connection.execute("SELECT * FROM meta")
        return dict(
            zip((column[0] for column in cursor.description), cursor.fetchone(), strict=True)
        )

    def _cite(self, source: CorpusSource, article: CorpusArticle) -> CorpusPassage:
        terms = self._catalogue.terms(source)
        return CorpusPassage(
            text=article.text,
            source=source.value,
            article_id=article.article_id,
            revision_id=article.revision_id,
            revision_date=article.revision_date,
            title=article.title,
            url=article.url,
            licence=terms.licence,
            licence_url=terms.licence_url,
            share_alike=terms.share_alike,
            attribution=(
                f'"{article.title}" by {terms.contributors}, {article.url}, revision '
                f"{article.revision_id} of {article.revision_date}, {terms.licence} "
                f"({terms.licence_url}). Changed: wikitext converted to plain text and excerpted."
            ),
        )

    def _split(self, text: str) -> list[str]:
        """Paragraphs packed into passages; a paragraph longer than one is cut."""
        passages: list[str] = []
        current = ""
        for paragraph in text.split("\n\n"):
            if current and len(current) + len(paragraph) + 2 > self._PASSAGE_CHARS:
                passages.append(current)
                current = ""
            current = f"{current}\n\n{paragraph}" if current else paragraph
            while len(current) > self._PASSAGE_CHARS:
                passages.append(current[: self._PASSAGE_CHARS])
                current = current[self._PASSAGE_CHARS :]
        passages.append(current)  # never empty: the reader skips an article with no words
        return passages

    def _row(self, article: CorpusArticle, text: str) -> tuple[str, str, str, str, str, str]:
        return (
            article.article_id,
            article.revision_id,
            article.revision_date,
            article.url,
            article.title,
            text,
        )
