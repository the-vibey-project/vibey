# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`qwenloop model bench`, the script it replays and the evidence it keeps (8.d, 10.f)."""

import json
import re
import subprocess
from collections.abc import AsyncIterator, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from vibey.cli.qwenloop.controllers.qwenloop_app import QwenloopApp
from vibey.cli.qwenloop.services.model_bench_command import ModelBenchCommand
from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.chat_chunk import ChatChunk
from vibey.domain.qwenloop.models.server_info import ServerInfo
from vibey.domain.qwenloop.services.model_catalogue import ModelCatalogue
from vibey.infrastructure.qwenloop.repositories.evidence_log import EvidenceLog
from vibey.infrastructure.qwenloop.services.bench_script_loader import BenchScriptLoader
from vibey.infrastructure.qwenloop.services.repo_head_reader import RepoHeadReader

REPO = Path(__file__).resolve().parents[2]
SEEDS = REPO / "research" / "model-bench" / "model-evidence.jsonl"
SOURCE = REPO / "docs" / "plans" / "qwenstorm-3.0.0" / "bench" / "results.jsonl"


class _Server:
    profile = None

    def __init__(self, *, down: bool = False, breaks: bool = False, info: bool = True) -> None:
        self.down = down
        self.breaks = breaks
        self.info = info
        self.turns = 0

    async def check(self) -> str:
        if self.down:
            raise RuntimeError("endpoint down")
        return "m"

    def inspect(self, profile: object) -> ServerInfo | None:
        if not self.info:
            return None
        return ServerInfo(
            backend=Backend.OPENAI_COMPAT,
            profile="m",
            endpoint="http://x",
            owned=False,
            healthy=False,
        )

    async def chat_stream(
        self, info: ServerInfo, messages: Sequence[ChatMessage]
    ) -> AsyncIterator[ChatChunk]:
        self.turns += 1
        if self.breaks:
            raise RuntimeError("turn failed")
        yield ChatChunk(text="ok", input_tokens=9, output_tokens=2)


class _Clock:
    def __init__(self) -> None:
        self.seconds = 0.0

    def monotonic(self) -> float:
        self.seconds += 1.0
        return self.seconds

    def now(self) -> datetime:
        return datetime(2026, 3, 4, tzinfo=UTC)


class _Git:
    def __init__(self, returncode: int = 0) -> None:
        self.returncode = returncode
        self.argv: list[str] = []

    def __call__(self, argv: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        self.argv = argv
        return subprocess.CompletedProcess(argv, self.returncode, "abc123\n", "no repo\n")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    for name in (BenchScriptLoader.OPENING_FILE, *BenchScriptLoader.BENCH_FILES):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("x" * 9_000, encoding="utf-8")
    return root


def _command(server: _Server, git: _Git | None = None) -> ModelBenchCommand:
    return ModelBenchCommand(
        server_for=lambda tag: server,  # type: ignore[arg-type,return-value]
        clock=_Clock(),
        head_reader=RepoHeadReader(git or _Git()),
    )


def _exit_code(command: ModelBenchCommand, entry: str, repo: Path, out: Path | None = None) -> int:
    with pytest.raises(typer.Exit) as exit_info:
        command.run(entry, turns=2, repo=repo, evidence_file=out)
    return exit_info.value.exit_code


def test_the_loader_reads_the_declared_files_truncated(repo: Path) -> None:
    script = BenchScriptLoader().load(repo)

    assert len(script.opening) == 6_000 + len(BenchScriptLoader.OPENING_SUFFIX)
    assert [path for path, _ in script.tool_results] == list(BenchScriptLoader.BENCH_FILES)
    assert {len(text) for _, text in script.tool_results} == {7_000}


def test_every_declared_bench_file_is_in_this_tree() -> None:
    declared = (BenchScriptLoader.OPENING_FILE, *BenchScriptLoader.BENCH_FILES)

    assert [name for name in declared if not (REPO / name).is_file()] == []


def test_the_command_prints_each_turn_and_the_summary(repo: Path, capsys) -> None:
    _command(_Server()).run("gpt-oss-20b", turns=2, repo=repo, evidence_file=None)

    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [line["turn"] for line in lines[:-1]] == [1, 2]
    assert lines[-1]["method"] == "qwenloop-turn-v1"


def test_each_run_appends_one_evidence_line(repo: Path, tmp_path: Path) -> None:
    out = tmp_path / "evidence" / "e.jsonl"
    git = _Git()
    for _ in range(2):
        _command(_Server(), git).run("gpt-oss-20b", turns=1, repo=repo, evidence_file=out)

    first, second = [json.loads(line) for line in out.read_text().splitlines()]
    assert first == second
    assert (first["entry"], first["recorded"], first["repo_head"]) == (
        "gpt-oss-20b",
        "2026-03-04",
        "abc123",
    )
    assert set(first["machine"]) == {"os", "arch"}
    assert git.argv == ["git", "-C", str(repo), "rev-parse", "HEAD"]


def test_a_log_without_a_final_newline_keeps_its_last_record_whole(tmp_path: Path) -> None:
    out = tmp_path / "e.jsonl"
    out.write_bytes(b'{"a": 1}')

    EvidenceLog().append(out, {"b": 2})

    assert out.read_bytes() == b'{"a": 1}\n{"b": 2}\n'


def test_an_unknown_entry_exits_2_and_lists_the_names(repo: Path, capsys) -> None:
    assert _exit_code(_command(_Server()), "nope", repo) == 2
    assert "gpt-oss-20b" in capsys.readouterr().err


def test_an_entry_without_an_ollama_tag_exits_2(repo: Path, capsys) -> None:
    entry = next(e for e in ModelCatalogue().entries() if e.gguf is not None)
    catalogue = ModelCatalogue((replace(entry, ollama=None),))
    command = ModelBenchCommand(server_for=lambda tag: _Server(), catalogue=catalogue)

    assert _exit_code(command, entry.name, repo) == 2
    assert "has no Ollama tag" in capsys.readouterr().err


def test_a_missing_file_exits_2_before_the_model_is_asked(repo: Path, capsys) -> None:
    (repo / BenchScriptLoader.BENCH_FILES[6]).unlink()
    server = _Server()

    assert _exit_code(_command(server), "gpt-oss-20b", repo) == 2
    assert BenchScriptLoader.BENCH_FILES[6] in capsys.readouterr().err
    assert server.turns == 0


def test_no_commit_exits_2_before_any_turn(repo: Path, tmp_path: Path, capsys) -> None:
    server = _Server()

    code = _exit_code(_command(server, _Git(returncode=128)), "gpt-oss-20b", repo, tmp_path / "e")

    assert (code, server.turns) == (2, 0)
    assert "no repo" in capsys.readouterr().err


@pytest.mark.parametrize("server", [_Server(down=True), _Server(breaks=True), _Server(info=False)])
def test_a_failed_bench_exits_1_and_records_nothing(
    repo: Path, tmp_path: Path, server: _Server
) -> None:
    out = tmp_path / "e.jsonl"

    assert _exit_code(_command(server), "gpt-oss-20b", repo, out) == 1
    assert not out.exists()


def test_the_cli_wires_the_command() -> None:
    result = CliRunner().invoke(QwenloopApp.app, ["model", "bench", "nope"])

    assert result.exit_code == 2
    assert "unknown catalogue entry" in result.output


def test_the_seeded_evidence_names_catalogue_entries_and_matches_its_source() -> None:
    seeds = [json.loads(line) for line in SEEDS.read_text(encoding="utf-8").splitlines()]
    source = {
        row["label"]: row
        for row in map(json.loads, SOURCE.read_text(encoding="utf-8").splitlines())
        if row.get("summary")
    }
    names = {entry.name for entry in ModelCatalogue().entries()}

    assert [seed["label"] for seed in seeds] == list(source)
    for seed in seeds:
        assert seed["entry"] in names
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", seed["recorded"])
        assert seed["method"] == "bench.py-replay-v1"
        row = source[seed["label"]]
        assert seed["total_wall_s"] == row["total_wall_s"]
        assert seed["final_ctx_tokens"] == row["final_ctx_tokens"]
        # The source's 0.0 means the Ollama run reported no timings: unknown, not zero (10.f).
        assert seed["mean_gen_tps"] == (row["mean_gen_tps"] or None)


def test_the_cli_attaches_to_the_named_endpoint(repo: Path) -> None:
    result = CliRunner().invoke(
        QwenloopApp.app,
        [
            "model",
            "bench",
            "gpt-oss-20b",
            "--repo",
            str(repo),
            "--base-url",
            "http://127.0.0.1:9/v1",
        ],
    )

    assert result.exit_code == 1
    assert "127.0.0.1:9" in result.output
