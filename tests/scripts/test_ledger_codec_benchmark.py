# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`scripts/ledger_codec_benchmark.py`: the codecs, the chunk rule, the append-only record,
the generated table and its drift check (ADR-0122, vibey#1521).

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from scripts import ledger_codec_benchmark as lcb
from scripts import minimum_specs as ms
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.services.ledger import Ledger
from vibey.infrastructure.engine.services.ledger_lines import LedgerLines

REPO = Path(__file__).resolve().parents[2]
SETTINGS = lcb.BenchmarkSettings.load(REPO / lcb.DEFAULT_CONFIG)
PROJECT = UUID(int=1)


def events(count: int, project: UUID = PROJECT) -> tuple[LedgerEvent, ...]:
    made = []
    for seq in range(1, count + 1):
        payload = {"text": f"event number {seq} " * 4}
        made.append(
            LedgerEvent(
                event_id=UUID(int=seq + project.int * 10_000),
                project_id=project,
                cycle=1,
                phase=Phase.BUILD,
                seq=seq,
                kind=EventKind.ARTIFACT_PRODUCED,
                engine_id=None,
                job_id=None,
                causation_id=None,
                correlation_id=UUID(int=9),
                provenance=Provenance.TRUSTED,
                produced_at=datetime(2026, 1, 1, tzinfo=UTC),
                payload=payload,
                digest=Ledger.digest_event(payload),
            )
        )
    return tuple(made)


class Ticks:
    """A timer that advances one second a call."""

    def __init__(self) -> None:
        self._count = itertools.count()

    def __call__(self) -> float:
        return float(next(self._count))


class InProcess:
    def run(
        self,
        codec_name: str,
        window: int,
        corpora: Sequence[tuple[Any, ...]],
        runs: int,
    ) -> dict[str, Any]:
        return lcb.CellMeter(timer=Ticks()).measure(codec_name, window, corpora, runs)


class Commands:
    def __init__(self, returncode: int = 0) -> None:
        self.returncode = returncode

    def run(
        self,
        argv: Sequence[str],
        *,
        timeout: float,
        env: Mapping[str, str] | None = None,
        cwd: str | None = None,
    ) -> ms.CommandResult:
        stdout = "abc123def456\n" if argv[0] == "git" else ""
        return ms.CommandResult(self.returncode, stdout, "", 0.0)


class Clock:
    def now(self) -> str:
        return "2026-12-27T00:00:00.000Z"


class Ledgers:
    def __init__(self, *corpora: tuple[LedgerEvent, ...]) -> None:
        self.corpora = list(corpora)

    def read(self) -> list[tuple[LedgerEvent, ...]]:
        return self.corpora


def settings(**changes: Any) -> lcb.BenchmarkSettings:
    values = {
        "record": "record.jsonl",
        "page": "page.md",
        "codecs": ("zlib-9", "lz4"),
        "windows": (4, 64),
        "baseline_codec": "zlib-9",
        "runs": 2,
        **changes,
    }
    return lcb.BenchmarkSettings(**values)


def benchmark(tmp_path: Path, said: list[str], *, returncode: int = 0) -> lcb.LedgerCodecBenchmark:
    (tmp_path / "page.md").write_text(f"# t\n\n{lcb.BEGIN}\n{lcb.END}\nafter\n", encoding="utf-8")
    return lcb.LedgerCodecBenchmark(
        tmp_path,
        settings(),
        isolator=InProcess(),
        runner=Commands(returncode),
        clock=Clock(),
        out=said.append,
    )


def test_the_committed_page_matches_the_committed_record() -> None:
    assert lcb.LedgerCodecBenchmark.main(["render", "--check"], root=REPO) == 0


def test_the_committed_record_holds_measured_figures_and_no_project() -> None:
    runs = lcb.BenchmarkRecord(REPO / SETTINGS.record).runs()
    assert any(cell["status"] == "measured" for run in runs for cell in run["cells"])
    assert all(
        set(corpus) == {"digest_range", "events"} for run in runs for corpus in run["corpora"]
    )


def test_the_page_is_in_the_reference_nav_and_linked_from_the_publication_guide() -> None:
    nav = (REPO / "properdocs.yml").read_text(encoding="utf-8")
    assert "Ledger benchmarks: reference/ledger-benchmarks.md" in nav
    guide = (REPO / "docs/guides/ledger-publication.md").read_text(encoding="utf-8")
    assert "../reference/ledger-benchmarks.md" in guide


@pytest.mark.parametrize(
    "name", [name for name in SETTINGS.codecs if name.partition("-")[0] in ("zlib", "lzma", "bz2")]
)
def test_every_standard_library_codec_reproduces_its_input(name: str) -> None:
    codec = lcb.CodecCatalog().codec(name)
    assert not isinstance(codec, str)
    assert codec.decompress(codec.compress(b"ledger " * 100)) == b"ledger " * 100


def test_a_codec_that_cannot_be_imported_is_a_reason_not_a_figure() -> None:
    def missing(name: str) -> Any:
        raise ImportError(name)

    assert "zstd" in str(lcb.CodecCatalog(missing).codec("zstd-3"))
    assert "lz4" in str(lcb.CodecCatalog().codec("lz4"))


def test_zstd_is_used_where_the_standard_library_has_it() -> None:
    class Zstd:
        @staticmethod
        def compress(data: bytes, level: int) -> bytes:
            return bytes([level]) + data

        @staticmethod
        def decompress(data: bytes) -> bytes:
            return data[1:]

    codec = lcb.CodecCatalog(lambda name: Zstd).codec("zstd-19")
    assert not isinstance(codec, str)
    assert codec.compress(b"x") == b"\x13x"
    assert codec.decompress(b"\x13x") == b"x"


def test_only_whole_windows_are_measured() -> None:
    cell = lcb.CellMeter(timer=Ticks()).measure("zlib-9", 4, [events(10)], 3)
    assert (cell["status"], cell["segments"], cell["events"]) == ("measured", 2, 8)
    lines = LedgerLines.ledger_lines()
    assert cell["plaintext_bytes"] == sum(len(lines.encode(e)) + 1 for e in events(8))
    assert 0 < cell["stored_bytes"] < cell["plaintext_bytes"]
    assert cell["restore_cold_p95_ms"] == 1000.0
    assert cell["restore_all_warm_ms"] == 2000.0
    assert cell["peak_rss_bytes"] > 0


def test_the_baseline_compresses_each_record_alone() -> None:
    cell = lcb.CellMeter().measure("zlib-9", lcb.PER_RECORD, [events(3)], 2)
    assert (cell["segments"], cell["events"]) == (3, 3)


def test_a_window_no_corpus_fills_is_skipped_with_the_reason() -> None:
    cell = lcb.CellMeter().measure("zlib-9", 64, [events(3)], 2)
    assert cell == {
        "codec": "zlib-9",
        "window": 64,
        "status": "skipped",
        "reason": "no corpus holds a whole window of 64 records",
    }


class Padding:
    """Gives back a space more than it was given: still JSON, no longer the same bytes."""

    def codec(self, name: str) -> Any:
        return lcb.StdlibCodec(lambda data: data + b" ", lambda data: data)


def test_a_codec_that_loses_a_byte_fails_the_run() -> None:
    with pytest.raises(ValueError, match="bit for bit"):
        lcb.CellMeter(Padding()).measure("x", lcb.PER_RECORD, [events(1)], 2)


def test_a_restore_that_returns_the_wrong_record_fails_the_run() -> None:
    lines = LedgerLines.ledger_lines()
    other = lines.encode(events(2)[1]).encode()

    class Swaps:
        def codec(self, name: str) -> Any:
            return lcb.StdlibCodec(lambda data: data, lambda data: other)

    with pytest.raises(ValueError, match="restored 0 of 1"):
        lcb.CellMeter(Swaps()).measure("x", lcb.PER_RECORD, [events(1)], 2)


def test_a_cell_measured_in_a_child_process_matches_one_measured_here() -> None:
    here = lcb.CellMeter().measure("zlib-9", 4, [events(8)], 2)
    there = lcb.ProcessIsolator().run("zlib-9", 4, [events(8)], 2)
    assert there["stored_bytes"] == here["stored_bytes"]
    assert there["status"] == "measured"


def test_measure_appends_and_never_rewrites(tmp_path: Path) -> None:
    said: list[str] = []
    bench = benchmark(tmp_path, said)
    assert bench.measure(Ledgers(events(8), ())) == 0
    first = (tmp_path / "record.jsonl").read_text(encoding="utf-8")
    assert bench.measure(Ledgers(events(8))) == 0
    text = (tmp_path / "record.jsonl").read_text(encoding="utf-8")
    assert text.startswith(first)
    run = json.loads(first)
    assert run["commit"] == "abc123def456"
    assert run["corpora"] == [{"digest_range": Ledger.digest_range(events(8)), "events": 8}]
    assert [(c["codec"], c["window"], c["status"]) for c in run["cells"]] == [
        ("zlib-9", 1, "measured"),
        ("zlib-9", 4, "measured"),
        ("zlib-9", 64, "skipped"),
        ("lz4", 4, "skipped"),
        ("lz4", 64, "skipped"),
    ]
    assert "event number" not in text
    assert str(PROJECT) not in text


def test_an_empty_ledger_records_nothing(tmp_path: Path) -> None:
    said: list[str] = []
    assert benchmark(tmp_path, said).measure(Ledgers(())) == 1
    assert not (tmp_path / "record.jsonl").exists()


def test_check_fails_on_drift_and_render_repairs_it(tmp_path: Path) -> None:
    said: list[str] = []
    bench = benchmark(tmp_path, said, returncode=1)
    bench.render(check=False)
    assert "No run has been recorded" in (tmp_path / "page.md").read_text(encoding="utf-8")
    assert bench.render(check=True) == 0
    assert bench.measure(Ledgers(events(8))) == 0
    before = (tmp_path / "page.md").read_text(encoding="utf-8")
    assert bench.render(check=True) == 1
    assert (tmp_path / "page.md").read_text(encoding="utf-8") == before
    assert bench.render(check=False) == 0
    assert bench.render(check=True) == 0
    page = tmp_path / "page.md"
    text = page.read_text(encoding="utf-8")
    assert "commit `unknown`" in text
    assert "not measured: no corpus holds a whole window of 64 records" in text
    assert text.endswith("after\n")
    page.write_text(text.replace("| 8 |", "| 9 |", 1), encoding="utf-8")
    assert bench.render(check=True) == 1


def test_a_page_without_the_block_is_refused() -> None:
    with pytest.raises(ValueError, match="GENERATED"):
        lcb.BenchmarkPage().rendered("# nothing", [])


def test_a_line_of_another_schema_is_refused(tmp_path: Path) -> None:
    record = tmp_path / "record.jsonl"
    record.write_text('{"schema":"other"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="record.jsonl:1"):
        lcb.BenchmarkRecord(record).runs()


def test_unknown_host_facts_and_memory_are_shown_as_unknown() -> None:
    cell = lcb.CellMeter().measure("zlib-9", 4, [events(4)], 2) | {"peak_rss_bytes": None}
    run = {
        "machine": {"system": "Plan9"},
        "measured_at": "now",
        "commit": "c",
        "python": "3",
        "zlib": "1",
        "runs": 2,
        "load_average": [1.0, 2.0],
        "corpora": [],
        "cells": [cell],
    }
    text = lcb.BenchmarkPage().rendered(f"{lcb.BEGIN}{lcb.END}", [run])
    assert "CPU unknown, unknown cores, memory unknown, Plan9" in text
    assert text.count("| unknown |") == 1


def test_a_jsonl_corpus_is_grouped_by_project_and_ordered(tmp_path: Path) -> None:
    other = UUID(int=2)
    lines = LedgerLines.ledger_lines()
    mixed = [*reversed(events(3)), *events(2, other)]
    path = tmp_path / "ledger.jsonl"
    path.write_text("".join(lines.encode(e) + "\n" for e in mixed), encoding="utf-8")
    read = lcb.JsonlCorpusReader([path]).read()
    assert [[e.seq for e in corpus] for corpus in read] == [[1, 2, 3], [1, 2]]


def test_the_command_measures_a_file(tmp_path: Path) -> None:
    (tmp_path / "scripts").mkdir()
    config = (REPO / lcb.DEFAULT_CONFIG).read_text(encoding="utf-8")
    config = config.replace("docs/measurements/ledger-codec.jsonl", "record.jsonl")
    config = config.replace("runs = 5", "runs = 2")
    config = config.replace("windows = [256, 1024, 4096]", "windows = [2]")
    codecs = config[config.index("codecs = [") : config.index("]", config.index("codecs = [")) + 1]
    config = config.replace(codecs, 'codecs = ["lz4"]')
    (tmp_path / lcb.DEFAULT_CONFIG).write_text(config, encoding="utf-8")
    ledger = tmp_path / "ledger.jsonl"
    lines = LedgerLines.ledger_lines()
    ledger.write_text("".join(lines.encode(e) + "\n" for e in events(2)), encoding="utf-8")
    assert lcb.LedgerCodecBenchmark.main(["measure", "--corpus", str(ledger)], root=tmp_path) == 0
    assert len(lcb.BenchmarkRecord(tmp_path / "record.jsonl").runs()) == 1


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [("runs = 5", "runs = 1", "at least 2"), ("windows = [256", "windows = [1", "more than one")],
)
def test_a_configuration_that_cannot_measure_is_refused(
    tmp_path: Path, field: str, value: str, message: str
) -> None:
    config = tmp_path / "c.toml"
    text = (REPO / lcb.DEFAULT_CONFIG).read_text(encoding="utf-8")
    config.write_text(text.replace(field, value), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        lcb.BenchmarkSettings.load(config)
