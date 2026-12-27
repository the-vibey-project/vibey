# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey corpus build` and `vibey corpus query` (ADR-0139)."""

import json
from pathlib import Path

from typer.testing import CliRunner

from tests.fakes.encyclopaedia import MiniDump
from vibey.cli.engine.controllers.main import Main

runner = CliRunner()


def test_build_then_query_prints_a_cited_packet(tmp_path: Path) -> None:
    dump = MiniDump().write(tmp_path)
    index = str(tmp_path / "wiki.sqlite3")

    built = runner.invoke(
        Main.app,
        ["corpus", "build", str(dump), "--dump-date", "2026-12-01", "--index", index],
    )
    asked = runner.invoke(Main.app, ["corpus", "query", "banana", "--index", index])

    assert built.exit_code == 0 and "indexed 2 wikipedia articles" in built.output
    assert asked.exit_code == 0
    assert json.loads(asked.output)["passages"][0]["licence"] == "CC BY-SA 4.0"


def test_a_refusal_and_a_missing_index_exit_1(tmp_path: Path) -> None:
    dump = MiniDump().write(tmp_path)
    index = str(tmp_path / "wiki.sqlite3")
    refused = runner.invoke(
        Main.app,
        [
            "corpus",
            "build",
            str(dump),
            "--dump-date",
            "2026-12-01",
            "--source",
            "grokipedia",
            "--index",
            index,
        ],
    )
    undated = runner.invoke(
        Main.app, ["corpus", "build", str(dump), "--dump-date", "latest", "--index", index]
    )
    asked = runner.invoke(Main.app, ["corpus", "query", "banana", "--index", index])

    assert (refused.exit_code, undated.exit_code, asked.exit_code) == (1, 1, 1)
    assert "corpus not built" in refused.output and "corpus not read" in asked.output
