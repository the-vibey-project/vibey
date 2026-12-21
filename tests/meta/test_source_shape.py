# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`src/vibey` has the declared shape: one class per file, behind its interface (ADR-0117, 0118, 0119).

The checker is `scripts/source_shape.py`. The first half of this file proves each rule fires and a
conforming tree is clean, on trees built here; the second half holds the real tree to it. A rule
that only ever ran on the real tree could be satisfied by the checker being wrong.
"""

from __future__ import annotations

from pathlib import Path
from textwrap import dedent

import pytest

from scripts.source_shape import SourceShape

LAYOUT = {
    "layers": ["domain", "application", "infrastructure", "cli"],
    "contexts": ["engine", "gh"],
    "shell_folders": ["models", "contracts"],
    "behaviour_folders": ["services", "repositories", "controllers"],
    "interface_folder": "interfaces",
    "package_data": ["py.typed", "**/templates/**"],
}

CLEAN = {
    "domain/engine/models/plan.py": """
        from dataclasses import dataclass


        @dataclass(frozen=True)
        class Plan:
            name: str

            @property
            def label(self) -> str:
                return self.name

            def to_dict(self) -> dict[str, str]:
                return {"name": self.name}
    """,
    "domain/engine/services/planner.py": """
        from __future__ import annotations

        from typing import TYPE_CHECKING

        from vibey.domain.engine.engine.services.interfaces.planner_interface import PlannerInterface

        if TYPE_CHECKING:
            from vibey.domain.engine.engine.models.plan import Plan


        class Planner(PlannerInterface):
            LIMIT = 3

            def plan(self, name: str) -> Plan:
                raise NotImplementedError
    """,
    "domain/engine/services/interfaces/planner_interface.py": """
        from __future__ import annotations

        from typing import TYPE_CHECKING, Protocol

        if TYPE_CHECKING:
            from vibey.domain.engine.engine.models.plan import Plan


        class PlannerInterface(Protocol):
            def plan(self, name: str) -> Plan: ...
    """,
}


def build(root: Path, files: dict[str, str]) -> SourceShape:
    for relative, body in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(body).lstrip("\n"), encoding="utf-8")
    return SourceShape(root, LAYOUT)


def codes(shape: SourceShape) -> set[str]:
    return {line.split(" ", 1)[0] for line in shape.violations()}


def test_a_conforming_tree_is_clean(tmp_path: Path) -> None:
    shape = build(tmp_path, CLEAN)
    assert shape.violations() == []


@pytest.mark.parametrize(
    ("code", "relative", "body"),
    [
        ("S001", "domain/other/models/x.py", "class X:\n    pass\n"),
        ("S001", "domain/engine/widgets/x.py", "class X:\n    pass\n"),
        ("S001", "domain/engine/models/deep/er/x.py", "class X:\n    pass\n"),
        ("S002", "domain/engine/models/two.py", "class A:\n    pass\n\n\nclass B:\n    pass\n"),
        ("S002", "domain/engine/models/wrong_name.py", "class Other:\n    pass\n"),
        (
            "S003",
            "domain/engine/models/f.py",
            "def helper() -> int:\n    return 1\n\n\nclass F:\n    pass\n",
        ),
        ("S004", "domain/engine/models/c.py", "LIMIT = 3\n\n\nclass C:\n    pass\n"),
        ("S006", "domain/engine/__init__.py", "from x import y\n"),
    ],
)
def test_each_rule_fires_on_its_own_departure(
    tmp_path: Path, code: str, relative: str, body: str
) -> None:
    shape = build(tmp_path, {relative: body})
    assert code in codes(shape)


def test_a_service_must_name_its_interface_and_have_it_beside_it(tmp_path: Path) -> None:
    body = "class Svc:\n    def go(self) -> None:\n        pass\n"
    shape = build(tmp_path, {"domain/engine/services/svc.py": body})
    assert {line.split(":")[0] for line in shape.violations() if line.startswith("S007")} == {
        "S007 domain/engine/services/svc.py"
    }
    assert len([line for line in shape.violations() if line.startswith("S007")]) == 2


def test_an_interface_without_its_class_or_in_a_shell_folder_is_an_orphan(tmp_path: Path) -> None:
    proto = (
        "from typing import Protocol\n\n\nclass {name}(Protocol):\n    def go(self) -> None: ...\n"
    )
    shape = build(
        tmp_path,
        {
            "domain/engine/services/interfaces/ghost_interface.py": proto.format(
                name="GhostInterface"
            ),
            "domain/engine/models/interfaces/thing_interface.py": proto.format(
                name="ThingInterface"
            ),
        },
    )
    assert "S005" in codes(shape)
    assert len([line for line in shape.violations() if line.startswith("S005")]) == 2


def test_an_interface_may_import_only_the_standard_library_and_other_interfaces(
    tmp_path: Path,
) -> None:
    body = """
        import json
        from typing import Protocol

        import httpx
        from vibey.domain.engine.engine.services.interfaces.other_interface import OtherInterface
        from vibey.domain.engine.engine.services.thing import Thing


        class ThingInterface(Protocol):
            def go(self) -> None: ...
    """
    shape = build(
        tmp_path,
        {
            "domain/engine/services/thing.py": "class Thing:\n    def go(self) -> None:\n        pass\n",
            "domain/engine/services/interfaces/thing_interface.py": body,
        },
    )
    imports = [line for line in shape.violations() if line.startswith("S008")]
    assert len(imports) == 2
    assert any("httpx" in line for line in imports) and any(
        "services.thing" in line for line in imports
    )


def test_a_shell_in_a_behaviour_folder_and_behaviour_in_a_shell_folder_are_both_misfiled(
    tmp_path: Path,
) -> None:
    shape = build(
        tmp_path,
        {
            "domain/engine/services/value.py": "from dataclasses import dataclass\n\n\n@dataclass\nclass Value:\n    n: int\n",
            "domain/engine/models/doer.py": "class Doer:\n    def act(self) -> None:\n        pass\n",
        },
    )
    assert len([line for line in shape.violations() if line.startswith("S009")]) == 2


def test_an_interface_file_holds_one_protocol_named_for_the_file(tmp_path: Path) -> None:
    shape = build(
        tmp_path,
        {
            "domain/engine/services/thing.py": "class Thing:\n    def go(self) -> None:\n        pass\n",
            "domain/engine/services/interfaces/thing_interface.py": "class ThingInterface:\n    def go(self) -> None: ...\n",
        },
    )
    assert "S010" in codes(shape)


def test_files_under_the_root_that_are_not_code_are_strays(tmp_path: Path) -> None:
    shape = build(tmp_path, CLEAN)
    (tmp_path / "py.typed").write_text("")
    (tmp_path / "infrastructure/gh/templates").mkdir(parents=True)
    (tmp_path / "infrastructure/gh/templates/hook.sh").write_text("#!/bin/sh\n")
    (tmp_path / "README.md").write_text("no\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_x.py").write_text("")
    assert shape.stray_files() == ["README.md"]


def test_the_counts_add_up_to_the_violations(tmp_path: Path) -> None:
    shape = build(tmp_path, {"domain/other/models/x.py": "LIMIT = 1\n\n\nclass X:\n    pass\n"})
    assert sum(shape.counts().values()) == len(shape.violations())


# -- the real tree ---------------------------------------------------------------------------------


def test_src_vibey_has_the_declared_shape() -> None:
    shape = SourceShape.from_repository()
    found = shape.violations()
    summary = ", ".join(f"{code}={n}" for code, n in sorted(shape.counts().items()))
    assert not found, (
        f"{len(found)} departures from the declared shape ({summary}); "
        "run `python scripts/source_shape.py` for every one\n" + "\n".join(found[:25])
    )
