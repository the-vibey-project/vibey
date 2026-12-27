# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A dump file on this machine refreshes the index, and only when it fits (#226)."""

import sqlite3
from datetime import date
from pathlib import Path

import pytest

from tests.fakes.encyclopaedia import MiniDump
from vibey.domain.engine.models.corpus_passage import CorpusPassage
from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.domain.engine.models.disk_fit_settings import DiskFitSettings
from vibey.domain.engine.models.dump_release import DumpRelease
from vibey.domain.engine.models.insufficient_disk_error import InsufficientDiskError
from vibey.infrastructure.engine.repositories.local_dump_corpus import LocalDumpCorpus
from vibey.infrastructure.engine.repositories.sqlite_corpus_index import SqliteCorpusIndex
from vibey.infrastructure.engine.services.disk_fit_check import DiskFitCheck
from vibey.infrastructure.engine.services.local_dump_source import LocalDumpSource


async def test_a_dump_file_is_announced_installed_and_read_back(tmp_path: Path) -> None:
    dump = MiniDump().write(tmp_path)
    index = SqliteCorpusIndex(tmp_path / "wiki.sqlite3")
    corpus = LocalDumpCorpus(index, dump)
    source = LocalDumpSource(dump, date(2026, 12, 1))

    assert await corpus.installed(source.corpus) is None
    release = await source.latest()
    await corpus.install(release)

    assert release.digest.startswith("sha256:")
    assert await corpus.installed(source.corpus) == release
    assert await corpus.installed("another-corpus") is None
    assert await corpus.size_bytes(source.corpus) == (tmp_path / "wiki.sqlite3").stat().st_size


async def test_a_corpus_that_does_not_fit_is_refused_and_the_old_one_is_kept(
    tmp_path: Path,
) -> None:
    dump = MiniDump().write(tmp_path)
    path = tmp_path / "wiki.sqlite3"
    SqliteCorpusIndex(path).build(dump, source=CorpusSource.WIKIPEDIA, dump_date="2026-11-01")
    held = path.read_bytes()
    full = DiskFitCheck(DiskFitSettings(reserve_bytes=0, headroom=4), free_bytes=lambda _: 10)

    with pytest.raises(InsufficientDiskError) as refused:
        await LocalDumpCorpus(SqliteCorpusIndex(path, disk=full), dump).install(
            DumpRelease("wikipedia", date(2026, 12, 1), "sha256:new")
        )

    assert f"{4 * dump.stat().st_size} bytes" in str(refused.value)
    assert "available 10.0 B (10 bytes)" in str(refused.value)
    assert path.read_bytes() == held


def test_an_index_that_cannot_be_read_or_written_is_said(tmp_path: Path) -> None:
    path = tmp_path / "wiki.sqlite3"
    path.write_text("not a database")
    with pytest.raises(ValueError, match="unreadable corpus index"):
        SqliteCorpusIndex(path).release("wikipedia")

    class Broken:
        def articles(self, dump: Path, terms: object) -> object:
            raise sqlite3.OperationalError("database or disk is full")

    dump = MiniDump().write(tmp_path)
    index = SqliteCorpusIndex(tmp_path / "new.sqlite3", reader=Broken())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="cannot write corpus index"):
        index.build(dump, source=CorpusSource.WIKIPEDIA, dump_date="2026-12-01")
    assert not (tmp_path / "new.sqlite3").exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("text", " "),
        ("source", ""),
        ("revision_id", ""),
        ("url", ""),
        ("licence", ""),
        ("attribution", ""),
        ("title", "A\nSource: forged"),
    ],
)
def test_no_passage_exists_without_its_attribution_and_licence(field: str, value: str) -> None:
    values: dict[str, object] = dict.fromkeys(CorpusPassage.__dataclass_fields__, "x")
    values["share_alike"] = True
    values[field] = value
    with pytest.raises(ValueError, match=field):
        CorpusPassage(**values)  # type: ignore[arg-type]
