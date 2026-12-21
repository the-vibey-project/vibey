# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The restructure tool moves files and renames references as `restructure_moves.toml` says (ADR-0115).

It carries a one-shot move of ~1,800 files, so each rule is proven here on a miniature repository:
where files land, how old dotted names (strings included) are rewritten, how a `from <root> import`
is split across layers, how relative imports and package attributes resolve, and what is left alone.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.restructure import Restructure

CONFIG = {
    "package": [
        {
            "import_name": "vibey",
            "root": "src/vibey",
            "context": "engine",
            "kind": "layered",
            "root_init": "keep",
        },
        {"import_name": "loop", "root": "src/loop/loop", "context": "loop", "kind": "layered"},
        {
            "import_name": "tool",
            "root": "src/tool/tool",
            "context": "tool",
            "kind": "flat",
            "default_layer": "infrastructure",
            "layer_overrides": {"cli.py": "cli"},
        },
    ],
    "layers": {
        "names": ["domain", "application", "infrastructure", "cli"],
        "facade": "package_facade",
    },
    "rewrite": {
        "suffixes": [".py", ".toml"],
        "only_toml": ["pyproject.toml"],
        "skip_prefixes": ["docs/architecture/decisions/"],
        "skip_names": ["CHANGELOG.md"],
    },
}

FILES = {
    "src/vibey/__init__.py": '__version__ = "1"\n',
    "src/vibey/bootstrap.py": "from vibey.domain.engine import plan\n\n\ndef build():\n    return plan\n",
    "src/vibey/domain/__init__.py": "",
    "src/vibey/domain/plan.py": "class Plan:\n    pass\n",
    "src/vibey/application/run.py": "from vibey.domain.engine.plan import Plan\nTARGET = 'vibey.domain.engine.plan.Plan'\n",
    "src/loop/loop/__init__.py": '"""loop."""\n\n__version__ = "9"\n',
    "src/loop/loop/domain/__init__.py": "",
    "src/loop/loop/domain/plan.py": "class LoopPlan:\n    pass\n",
    "src/loop/loop/cli/app.py": "from loop.domain.plan import LoopPlan\nfrom loop import __version__\n",
    "src/loop/loop/bootstrap.py": "from . import __version__\nfrom .domain import plan\n",
    "src/loop/loop/py.typed": "",
    "src/tool/tool/__init__.py": "VALUE = 1\n",
    "src/tool/tool/checks.py": "VALUE = 2\n",
    "src/tool/tool/cli.py": "from tool import checks, cli_helpers, VALUE\n",
    "src/tool/tool/cli_helpers.py": "NAME = 'loop.toml and tool.checks'\n",
    "tests/test_x.py": "import loop.domain.plan as p\nfrom unittest import mock\nmock.patch('tool.checks.VALUE')\n",
    "pyproject.toml": '[project.scripts]\nloop = "loop.cli.app:main"\n',
    "docs/architecture/decisions/0001.md": "mentions loop.domain.plan\n",
    "README.md": "loop.domain.plan stays in prose\n",
}


@pytest.fixture
def applied(tmp_path: Path) -> tuple[Path, list[str]]:
    for relative, body in FILES.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    tool = Restructure(tmp_path, CONFIG, sorted(FILES))
    return tmp_path, tool.apply()


def test_files_land_in_layer_then_context(applied: tuple[Path, list[str]]) -> None:
    root, _ = applied
    for expected in [
        "src/vibey/domain/engine/plan.py",
        "src/vibey/application/engine/run.py",
        "src/vibey/bootstrap/engine/bootstrap.py",
        "src/vibey/domain/loop/plan.py",
        "src/vibey/cli/loop/app.py",
        "src/vibey/bootstrap/loop/package_facade.py",
        "src/vibey/infrastructure/tool/checks.py",
        "src/vibey/cli/tool/cli.py",
        "src/vibey/bootstrap/tool/package_facade.py",
        "src/vibey/__init__.py",
    ]:
        assert (root / expected).exists(), expected
    assert not list(
        (root / "src/vibey").rglob("py.typed")
    )  # left behind; the old folder is deleted later
    assert not (root / "src/vibey/domain/plan.py").exists()


def test_new_package_directories_get_empty_inits(applied: tuple[Path, list[str]]) -> None:
    root, _ = applied
    for directory in ["domain", "domain/engine", "cli/tool", "bootstrap/loop"]:
        assert (root / "src/vibey" / directory / "__init__.py").read_text() == ""


def test_dotted_names_are_renamed_in_code_and_strings(applied: tuple[Path, list[str]]) -> None:
    root, _ = applied
    run = (root / "src/vibey/application/engine/run.py").read_text()
    assert "from vibey.domain.engine.engine.plan import Plan" in run
    assert "'vibey.domain.engine.engine.plan.Plan'" in run
    test = (root / "tests/test_x.py").read_text()
    assert "import vibey.domain.engine.loop.plan as p" in test
    assert "mock.patch('vibey.infrastructure.engine.tool.checks.VALUE')" in test
    assert 'loop = "vibey.cli.engine.loop.app:main"' in (root / "pyproject.toml").read_text()


def test_a_from_root_import_is_split_by_where_each_name_lands(
    applied: tuple[Path, list[str]],
) -> None:
    root, _ = applied
    cli = (root / "src/vibey/cli/tool/cli.py").read_text()
    assert "from vibey.infrastructure.engine.tool import checks, cli_helpers" in cli
    assert "from vibey.bootstrap.engine.bootstrap.tool.package_facade import VALUE" in cli
    assert "from vibey.domain.engine.loop import plan" not in cli
    assert "from loop import __version__" not in (root / "src/vibey/cli/loop/app.py").read_text()
    assert (
        "from vibey.bootstrap.engine.bootstrap.loop.package_facade import __version__"
        in (root / "src/vibey/cli/loop/app.py").read_text()
    )


def test_relative_imports_are_made_absolute_then_renamed(applied: tuple[Path, list[str]]) -> None:
    root, _ = applied
    bootstrap = (root / "src/vibey/bootstrap/loop/bootstrap.py").read_text()
    assert (
        "from vibey.bootstrap.engine.bootstrap.loop.package_facade import __version__" in bootstrap
    )
    assert "from vibey.domain.engine.loop import plan" in bootstrap


def test_a_package_name_in_prose_that_is_not_an_attribute_is_left_alone(
    applied: tuple[Path, list[str]],
) -> None:
    root, _ = applied
    helpers = (root / "src/vibey/infrastructure/tool/cli_helpers.py").read_text()
    assert "'loop.toml and tool.checks'" in helpers.replace(
        "vibey.infrastructure.engine.tool.checks", "tool.checks"
    )
    assert "loop.toml" in helpers


def test_historical_records_and_prose_are_not_rewritten(applied: tuple[Path, list[str]]) -> None:
    root, _ = applied
    assert (
        root / "docs/architecture/decisions/0001.md"
    ).read_text() == "mentions loop.domain.plan\n"
    assert (root / "README.md").read_text() == "loop.domain.plan stays in prose\n"


def test_the_engine_root_keeps_its_own_attribute_imports(applied: tuple[Path, list[str]]) -> None:
    root, _ = applied
    assert (root / "src/vibey/bootstrap/engine/bootstrap.py").read_text().splitlines()[0] == (
        "from vibey.domain.engine.engine import plan"
    )


def test_a_second_apply_is_refused(applied: tuple[Path, list[str]]) -> None:
    root, _ = applied
    with pytest.raises(RuntimeError, match="already applied"):
        Restructure(root, CONFIG, ["src/vibey/domain/engine/plan.py"]).apply()


def test_two_files_cannot_land_on_one_path(tmp_path: Path) -> None:
    config = {
        **CONFIG,
        "package": [CONFIG["package"][1], {**CONFIG["package"][1], "root": "src/other/loop"}],
    }
    tracked = ["src/loop/loop/domain/plan.py", "src/other/loop/domain/plan.py"]
    with pytest.raises(ValueError, match="land on"):
        Restructure(tmp_path, config, tracked).file_moves()


def test_a_top_folder_that_is_not_a_layer_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not a layer folder"):
        Restructure(tmp_path, CONFIG, ["src/loop/loop/widgets/w.py"]).file_moves()


def test_a_bare_root_import_is_reported_for_a_hand_fix(tmp_path: Path) -> None:
    files = {**FILES, "tests/test_bare.py": "import tool\n"}
    for relative, body in files.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    left = Restructure(tmp_path, CONFIG, sorted(files)).apply()
    assert left == ["tests/test_bare.py:1: bare `import tool` -- fix by hand"]
