# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The local corpus: built from a dump, read with no network (ADR-0141)."""

import bz2
import sqlite3
from pathlib import Path

import pytest

from tests.fakes.encyclopaedia import MiniDump
from vibey.domain.engine.models.corpus_source import CorpusSource
from vibey.infrastructure.engine.repositories.sqlite_corpus_index import SqliteCorpusIndex
from vibey.infrastructure.engine.services.corpus_location import CorpusLocation
from vibey.infrastructure.engine.services.user_state_folder import UserStateFolder

DUMP = MiniDump()


def _index(tmp_path: Path, dump: Path | None = None) -> SqliteCorpusIndex:
    index = SqliteCorpusIndex(tmp_path / "corpus" / "wiki.sqlite3")
    index.build(dump or DUMP.write(tmp_path), source=CorpusSource.WIKIPEDIA, dump_date="2026-12-01")
    return index


async def test_a_packet_cites_every_passage_with_its_licence(tmp_path: Path) -> None:
    packet = await _index(tmp_path).packet("OAuth device flow", max_passages=5, budget_chars=8_000)

    (passage,) = packet.passages  # the talk page and the redirect were never indexed
    assert passage.title == "OAuth"
    assert passage.source == "wikipedia"
    assert (passage.article_id, passage.revision_id) == ("1", "11")
    assert passage.url == "https://simple.wikipedia.org/w/index.php?title=OAuth&oldid=11"
    assert passage.licence == "CC BY-SA 4.0"
    assert passage.share_alike is True
    for required in (passage.url, "Wikipedia contributors", "CC BY-SA 4.0", "11", "Changed:"):
        assert required in passage.attribution
    assert passage.text.startswith("OAuth is a standard for authorization. The device flow")
    assert "with a code" in passage.text and "It was published & adopted." in passage.text
    for markup in ("Infobox", "nested", "table", "thumb", "hidden", "cite", "[[", "=="):
        assert markup not in passage.text
    assert packet.dump_date == "2026-12-01"
    assert packet.retrieval_latency_ns > 0


async def test_the_budget_and_the_passage_limit_hold(tmp_path: Path) -> None:
    index = _index(tmp_path)

    short = await index.packet("banana oauth", max_passages=5, budget_chars=10)
    one = await index.packet("banana oauth", max_passages=1, budget_chars=8_000)

    assert [len(passage.text) for passage in short.passages] == [10]
    assert len(one.passages) == 1


async def test_a_long_article_gives_one_passage_of_the_part_that_matched(tmp_path: Path) -> None:
    text = "\n\n".join(["filler " * 100, "zebra " * 300, "zebra stripes"])
    dump = DUMP.write(tmp_path, DUMP.xml(DUMP.page("9", "0", "Zebra", "99", text, False)))

    packet = await _index(tmp_path, dump).packet("zebra", max_passages=5, budget_chars=8_000)

    (passage,) = packet.passages
    assert len(passage.text) <= 1_200 and "zebra" in passage.text


async def test_a_query_with_no_words_or_no_match_is_empty(tmp_path: Path) -> None:
    index = _index(tmp_path)

    assert (await index.packet("a !!", max_passages=5, budget_chars=100)).passages == ()
    assert (await index.packet("quaternion", max_passages=5, budget_chars=100)).passages == ()


async def test_a_bz2_dump_is_read_and_a_rebuild_replaces(tmp_path: Path) -> None:
    packed = tmp_path / "mini.xml.bz2"
    packed.write_bytes(bz2.compress(DUMP.xml().encode()))
    index = _index(tmp_path, packed)

    count = index.build(packed, source=CorpusSource.WIKIPEDIA, dump_date="2026-12-02")

    assert count == 2
    packet = await index.packet("banana", max_passages=5, budget_chars=100)
    assert packet.dump_date == "2026-12-02" and len(packet.passages) == 1


def test_grokipedia_is_refused_and_nothing_is_written(tmp_path: Path) -> None:
    index = SqliteCorpusIndex(tmp_path / "wiki.sqlite3")

    with pytest.raises(ValueError, match="not been shown to allow local copying"):
        index.build(DUMP.write(tmp_path), source=CorpusSource.GROKIPEDIA, dump_date="2026-12-01")

    assert not (tmp_path / "wiki.sqlite3").exists()


@pytest.mark.parametrize(
    ("text", "complaint"),
    [
        (DUMP.xml(base="https://grokipedia.com/page/x"), "not from wikipedia"),
        (DUMP.xml(base="http://simple.wikipedia.org/wiki/Main_Page"), "not from wikipedia"),
        (DUMP.xml(base=None), "names no <siteinfo><base>"),
        ('<!DOCTYPE m [<!ENTITY a "a">]>' + DUMP.xml(), "declares a DTD or entity"),
        (DUMP.xml().replace("OAuth", "OAu\x00th"), "declares a DTD or entity"),
        ("<mediawiki><page>", "is not a MediaWiki XML export"),
        (DUMP.xml(pages=""), "holds no article"),
    ],
)
def test_a_dump_that_cannot_be_trusted_keeps_the_old_index(
    tmp_path: Path, text: str, complaint: str
) -> None:
    index = _index(tmp_path)
    path = tmp_path / "corpus" / "wiki.sqlite3"
    before = path.read_bytes()

    with pytest.raises(ValueError, match=complaint):
        index.build(
            DUMP.write(tmp_path, text, "bad.xml"),
            source=CorpusSource.WIKIPEDIA,
            dump_date="2026-12-02",
        )

    assert path.read_bytes() == before
    assert list(path.parent.iterdir()) == [path]


def test_pages_with_nothing_to_cite_are_left_out(tmp_path: Path) -> None:
    pages = (
        "<page><title>No revision</title><ns>0</ns><id>5</id></page>"
        + DUMP.page("6", "0", "Empty", "66", "{{only a template}}", False)
        + DUMP.page("7", "0", "Kept", "77", "Some text.", False)
    )
    index = SqliteCorpusIndex(tmp_path / "wiki.sqlite3")

    count = index.build(
        DUMP.write(tmp_path, DUMP.xml(pages)),
        source=CorpusSource.WIKIPEDIA,
        dump_date="2026-12-01",
    )

    assert count == 1


async def test_a_missing_or_broken_index_says_so(tmp_path: Path) -> None:
    missing = SqliteCorpusIndex(tmp_path / "none.sqlite3")
    with pytest.raises(FileNotFoundError, match="vibey corpus build"):
        await missing.packet("x", max_passages=1, budget_chars=500)

    broken = tmp_path / "broken.sqlite3"
    broken.write_text("not a database at all, only words" * 20)
    with pytest.raises(ValueError, match="unreadable corpus index"):
        await SqliteCorpusIndex(broken).packet("oauth", max_passages=1, budget_chars=500)


async def test_the_index_is_opened_read_only(tmp_path: Path) -> None:
    index = _index(tmp_path)
    path = tmp_path / "corpus" / "wiki.sqlite3"
    path.chmod(0o400)

    assert (await index.packet("banana", max_passages=1, budget_chars=500)).passages
    with sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True) as connection:
        assert connection.execute("SELECT source FROM meta").fetchone() == ("wikipedia",)


async def test_the_location_is_the_declared_file_or_the_persons_state_folder(
    tmp_path: Path,
) -> None:
    location = CorpusLocation(UserStateFolder(lambda _name: tmp_path))
    declared = tmp_path / "declared.sqlite3"

    for index, path in (
        (location.index(""), tmp_path / "corpus" / "wikipedia.sqlite3"),
        (location.index(str(declared)), declared),
    ):
        with pytest.raises(FileNotFoundError, match=str(path)):
            await index.packet("x", max_passages=1, budget_chars=500)


async def test_an_article_of_markup_alone_is_left_out(tmp_path: Path) -> None:
    pages = DUMP.page("7", "0", "Stub", "77", "{{stub}}", False)
    pages += DUMP.page("8", "0", "Fig", "88", "A fig is a fruit.", False)

    packet = await _index(tmp_path, DUMP.write(tmp_path, DUMP.xml(pages))).packet(
        "stub fig", max_passages=5, budget_chars=500
    )

    assert [passage.title for passage in packet.passages] == ["Fig"]


async def test_an_index_built_before_the_digest_is_searched_and_not_named_installed(
    tmp_path: Path,
) -> None:
    index = _index(tmp_path)
    with sqlite3.connect(tmp_path / "corpus" / "wiki.sqlite3") as connection:
        connection.execute("ALTER TABLE meta DROP COLUMN digest")

    assert (await index.packet("banana", max_passages=1, budget_chars=500)).passages
    with pytest.raises(ValueError, match="unreadable corpus index"):
        index.release("wikipedia")
