# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`.importlinter` is what the declared layout makes, and the contracts it makes bind (ADR-0115, 0118).

The generated contracts are run by `lint-imports` itself against a miniature tree built here: a
conforming tree is kept, and each planted departure is reported broken. A contract that has never
been seen to fail is a claim, not a gate.
"""

from __future__ import annotations

import configparser
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

import pytest

from scripts.importlinter_contracts import ImportlinterContracts

LAYOUT = {
    "root": "src/mini",
    "layers": ["domain", "application", "infrastructure", "cli", "bootstrap"],
    "contexts": ["engine", "gh", "claudeloop"],
    "shell_folders": ["models", "contracts"],
    "behaviour_folders": ["services", "repositories", "controllers"],
    "interface_folder": "interfaces",
    "context_imports": {"engine": ["gh"], "gh": [], "claudeloop": []},
    "domain": {"forbidden_external": ["httpx"]},
    "persistence": {"packages": ["sqlalchemy"], "free_layers": ["application", "tui"]},
}

FILES = {
    "domain/engine/models/plan.py": "class Plan:\n    pass\n",
    "domain/engine/repositories/store.py": "class Store:\n    pass\n",
    "domain/engine/services/planner.py": "from mini.domain.engine.models.plan import Plan\n\n\nclass Planner:\n    def go(self) -> Plan:\n        return Plan()\n",
    "domain/engine/services/interfaces/planner_interface.py": "from typing import Protocol\n\n\nclass PlannerInterface(Protocol):\n    def go(self) -> None: ...\n",
    "domain/gh/models/forge.py": "class Forge:\n    pass\n",
    "domain/gh/services/forges.py": "class Forges:\n    pass\n",
    "domain/gh/services/interfaces/forges_interface.py": "from typing import Protocol\n\n\nclass ForgesInterface(Protocol):\n    pass\n",
    "domain/claudeloop/models/turn.py": "class Turn:\n    pass\n",
    "infrastructure/engine/services/runner.py": "from mini.domain.engine.services.planner import Planner\nfrom mini.domain.gh.models.forge import Forge\nfrom mini.domain.gh.services.interfaces.forges_interface import ForgesInterface\n\n\nclass Runner:\n    pass\n",
    "infrastructure/engine/controllers/first.py": "class First:\n    pass\n",
    "infrastructure/engine/controllers/second.py": "class Second:\n    pass\n",
    "bootstrap/engine/controllers/root.py": "from mini.infrastructure.engine.services.runner import Runner\n\n\nclass Root:\n    pass\n",
}


def project(tmp_path: Path, extra: dict[str, str] | None = None) -> Path:
    """Write the miniature package and its generated `.importlinter`; return its directory."""
    for relative, body in {**FILES, **(extra or {})}.items():
        path = tmp_path / "src/mini" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(body), encoding="utf-8")
    for layer in LAYOUT["layers"]:  # a `layers` contract needs every declared layer to exist
        (tmp_path / "src/mini" / str(layer)).mkdir(parents=True, exist_ok=True)
    for directory in [
        tmp_path / "src/mini",
        *(p for p in (tmp_path / "src/mini").rglob("*") if p.is_dir()),
    ]:
        (directory / "__init__.py").touch()
    (tmp_path / ".importlinter").write_text(
        ImportlinterContracts(LAYOUT, tmp_path).render(), encoding="utf-8"
    )
    return tmp_path


def lint(directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - the interpreter running the suite, fixed arguments
        [
            sys.executable,
            "-c",
            "import sys; from importlinter.cli import lint_imports_command; sys.exit(lint_imports_command())",
            "--config",
            ".importlinter",
        ],
        cwd=directory,
        env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(directory / "src")},
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_conforming_tree_keeps_every_contract(tmp_path: Path) -> None:
    result = lint(project(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("contract", "extra"),
    [
        (
            "domain-independence",
            {
                "domain/engine/services/bad.py": "from mini.infrastructure.engine.services.runner import Runner\n\n\nclass Bad:\n    pass\n"
            },
        ),
        (
            "domain-independence",
            {"domain/engine/services/bad.py": "import httpx\n\n\nclass Bad:\n    pass\n"},
        ),
        (
            "context-gh",
            {
                "domain/gh/services/bad.py": "from mini.domain.engine.models.plan import Plan\n\n\nclass Bad:\n    pass\n"
            },
        ),
        (
            "context-engine",
            {
                "domain/engine/services/bad.py": "from mini.domain.claudeloop.models.turn import Turn\n\n\nclass Bad:\n    pass\n"
            },
        ),
        (
            "interfaces-declare-only",
            {
                "domain/engine/services/interfaces/bad_interface.py": "from mini.domain.engine.services.planner import Planner\n"
            },
        ),
        (
            "shells-are-plain",
            {
                "domain/engine/models/bad.py": "from mini.domain.engine.repositories.store import Store\n"
            },
        ),
        (
            "persistence-free",
            {"application/engine/services/bad.py": "import sqlalchemy\n\n\nclass Bad:\n    pass\n"},
        ),
        (
            "onion-layers",
            {
                "domain/engine/services/bad.py": "from mini.infrastructure.engine.services.runner import Runner\n\n\nclass Bad:\n    pass\n"
            },
        ),
    ],
)
def test_each_planted_departure_breaks_its_contract(
    tmp_path: Path, contract: str, extra: dict[str, str]
) -> None:
    directory = project(tmp_path, extra)
    result = lint(directory)
    assert result.returncode != 0, result.stdout
    config = configparser.ConfigParser()
    config.read(directory / ".importlinter")
    name = config[f"importlinter:contract:{contract}"]["name"]
    assert f"{name} BROKEN" in " ".join(result.stdout.split()), result.stdout  # the name wraps


def test_an_interface_may_import_another_contexts_interface(tmp_path: Path) -> None:
    extra = {
        "domain/gh/services/lens.py": "class Lens:\n    pass\n",
        "domain/gh/services/interfaces/lens_interface.py": "from typing import Protocol\n\n\nclass LensInterface(Protocol):\n    pass\n",
        "domain/engine/services/interfaces/planner_interface.py": "from typing import Protocol\n\nfrom mini.domain.gh.services.interfaces.lens_interface import LensInterface\n\n\nclass PlannerInterface(Protocol):\n    def go(self) -> LensInterface: ...\n",
    }
    assert lint(project(tmp_path, extra)).returncode == 0


def test_a_declared_edge_may_import_services_because_the_family_dogfoods_itself(
    tmp_path: Path,
) -> None:
    extra = {
        "domain/engine/services/uses_forges.py": "from mini.domain.gh.services.forges import Forges\n\n\nclass UsesForges:\n    forges = Forges\n",
    }
    assert lint(project(tmp_path, extra)).returncode == 0


def test_the_repository_importlinter_is_what_the_layout_makes() -> None:
    assert ImportlinterContracts.from_repository().differing() == []
