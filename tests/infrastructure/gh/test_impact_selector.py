# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The fail-safe rules of `vibey-gh test-impact select`, one test per rule.

The stance is `ci-areas`': a doubt selects the FULL suite and never a narrower one, and the
output names why. Every rule of the brief is pinned here against an in-memory map and a fake
view of the clone, so no test touches git or a real suite.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from vibey.infrastructure.gh.models.file_change import FileChange
from vibey.infrastructure.gh.models.git_error import GitError
from vibey.infrastructure.gh.models.impact_config import ImpactConfig
from vibey.infrastructure.gh.models.impact_map_error import ImpactMapError
from vibey.infrastructure.gh.services.impact_map import ImpactMap
from vibey.infrastructure.gh.services.impact_planner import ImpactPlanner
from vibey.infrastructure.gh.services.impact_selector import ImpactSelector
from vibey.infrastructure.gh.services.interfaces.impact_map_store_interface import (
    ImpactMapStoreInterface,
)
from vibey.infrastructure.gh.services.interfaces.impact_planner_interface import (
    ImpactPlannerInterface,
)
from vibey.infrastructure.gh.services.interfaces.impact_selector_interface import (
    ImpactSelectorInterface,
)
from vibey.infrastructure.gh.services.interfaces.repo_view_interface import RepoViewInterface
from vibey.infrastructure.gh.services.selection import Selection

COMMIT = "c" * 40
CONFIG = ImpactConfig(
    always_paths=("tests/meta", "tests/domain/test_domain_purity.py"),
    full_paths=(
        "**/conftest.py",
        "**/pyproject.toml",
        "uv.lock",
        ".coveragerc",
        ".pre-commit-config.yaml",
        ".github/**",
        "src/vibey/infrastructure/engine/db/migrations/**",
    ),
)
MAP = ImpactMap(
    commit=COMMIT,
    dirty=False,
    built_at="2026-12-19T00:00:00+00:00",
    sources={
        "src/vibey/domain/engine/a.py": ("tests/domain/test_a.py", "tests/domain/test_ab.py"),
        "src/vibey/domain/engine/b.py": ("tests/domain/test_ab.py",),
    },
    imports={"src/vibey/domain/engine/c.py": ("tests/domain/test_c.py",)},
)
FILES = {
    "tests/domain/test_a.py": "import vibey.domain.engine.a\n",
    "tests/domain/test_ab.py": "import vibey.domain.engine.a, vibey.domain.engine.b\n",
    "tests/domain/test_c.py": "from vibey.domain.engine import c\n",
    "tests/domain/test_docs.py": "text = open('docs/guide/start.md').read()\nimport vibey.domain.engine.new_mod\n",
    "tests/domain/test_domain_purity.py": "",
    "tests/meta/test_x.py": "",
    "tests/conftest.py": "",
    "src/vibey/domain/engine/a.py": "",
    "src/vibey/domain/engine/b.py": "",
    "src/vibey/domain/engine/new_mod.py": "",
    "docs/guide/start.md": "",
}


class FakeView(RepoViewInterface):
    """A clone held in a dict; `tracked` lists its files, `read` returns their text."""

    def __init__(
        self,
        files: dict[str, str] | None = None,
        *,
        ancestor: bool = True,
        changes: list[FileChange] | None = None,
        fail: str = "",
    ) -> None:
        self.files = dict(FILES if files is None else files)
        self.ancestor = ancestor
        self._changes = changes or []
        self.fail = fail
        self.asked: list[tuple[str, str]] = []

    def head(self) -> str:
        return COMMIT

    def is_dirty(self) -> bool:
        return False

    def is_ancestor(self, commit: str, of: str) -> bool:
        self.asked.append((commit, of))
        return self.ancestor

    def changes(self, base: str) -> list[FileChange]:
        if self.fail:
            raise GitError(self.fail)
        return list(self._changes)

    def changed_lines(self, base: str) -> dict[str, frozenset[int]]:
        return {}

    def tracked(self, *suffixes: str) -> list[str]:
        return [path for path in self.files if path.endswith(suffixes)]

    def read(self, path: str) -> str:
        return self.files.get(path, "")

    def relative(self, path: str) -> str:
        return path.removeprefix("/work/")

    def exists(self, path: str) -> bool:
        return path in self.files or path == "tests/meta"


def select(
    *changes: tuple[str, str],
    impact: ImpactMap = MAP,
    config: ImpactConfig = CONFIG,
    **view: object,
) -> Selection:
    selector = ImpactSelector(config, FakeView(**view))  # type: ignore[arg-type]
    return selector.select([FileChange(p, s) for s, p in changes], impact, base="origin/develop")


def modified(*paths: str) -> list[tuple[str, str]]:
    return [("M", path) for path in paths]


# ------------------------------------------------------------------ the map is trusted or not


def test_a_dirty_map_is_not_used() -> None:
    chosen = select(("M", "src/vibey/domain/engine/a.py"), impact=replace(MAP, dirty=True))
    assert chosen.full
    assert chosen.reasons == ("the map was built from a working tree with uncommitted changes",)


def test_a_map_built_at_a_commit_that_is_not_an_ancestor_of_the_base_is_not_used() -> None:
    view = FakeView(ancestor=False)
    chosen = ImpactSelector(CONFIG, view).select(
        [FileChange("src/vibey/domain/engine/a.py", "M")], MAP, base="origin/develop"
    )
    assert chosen.full
    assert chosen.reasons == (
        "the map was built at ccccccccc, which is not an ancestor of origin/develop",
    )
    assert view.asked == [(COMMIT, "origin/develop")]


# ------------------------------------------------------------------ (a) unknown means full


def test_a_changed_source_file_the_map_knows_selects_its_tests_and_names_them() -> None:
    chosen = select(("M", "src/vibey/domain/engine/a.py"))
    assert not chosen.full
    assert chosen.tests == ("tests/domain/test_a.py", "tests/domain/test_ab.py")
    assert chosen.reasons == ("src/vibey/domain/engine/a.py: its 2 covering test file(s) selected",)
    assert chosen.map_commit == COMMIT and chosen.base == "origin/develop"


def test_a_changed_source_file_absent_from_the_map_selects_full() -> None:
    chosen = select(
        ("M", "src/vibey/domain/engine/unmapped.py"), ("M", "src/vibey/domain/engine/a.py")
    )
    assert chosen.full and chosen.tests == () and chosen.always == ()
    assert chosen.reasons == (
        "src/vibey/domain/engine/unmapped.py: a source file the map has never seen",
    )
    assert chosen.changed == ("src/vibey/domain/engine/unmapped.py", "src/vibey/domain/engine/a.py")


def test_a_source_file_only_tests_import_is_known_through_the_static_imports() -> None:
    chosen = select(("M", "src/vibey/domain/engine/c.py"))
    assert not chosen.full and chosen.tests == ("tests/domain/test_c.py",)


# ------------------------------------------------------------------ (b) what can change every test


@pytest.mark.parametrize(
    "path",
    [
        "tests/conftest.py",
        "tests/domain/conftest.py",
        "conftest.py",
        "pyproject.toml",
        "pyproject.toml",
        "uv.lock",
        ".coveragerc",
        ".pre-commit-config.yaml",
        ".github/workflows/ci.yml",
        ".github/test-impact.toml",
        "src/vibey/infrastructure/engine/db/migrations/0042_x.sql",
    ],
)
def test_a_file_that_can_change_what_every_test_does_selects_full(path: str) -> None:
    chosen = select(("M", path), ("M", "src/vibey/domain/engine/a.py"))
    assert chosen.full and chosen.tests == ()
    assert len(chosen.reasons) == 1 and chosen.reasons[0].startswith(
        f"{path}: matches the full rule"
    )


@pytest.mark.parametrize(
    "path", ["tests/fakes/ledger.py", "tests/ledger_strategies.py", "tests/golden/x.json"]
)
def test_a_test_helper_fixture_fake_or_data_file_selects_full(path: str) -> None:
    chosen = select(("M", path))
    assert chosen.full
    assert chosen.reasons == (f"{path}: a helper, fixture or data file the tests may import",)


# ------------------------------------------------------------------ (c) the guards always run


def test_the_always_paths_are_in_every_selection() -> None:
    chosen = select(("M", "src/vibey/domain/engine/a.py"))
    assert chosen.always == ("tests/meta", "tests/domain/test_domain_purity.py")
    assert chosen.targets == (
        "tests/domain/test_a.py",
        "tests/domain/test_ab.py",
        "tests/domain/test_domain_purity.py",
        "tests/meta",
    )


def test_an_empty_change_still_carries_the_always_paths() -> None:
    chosen = select()
    assert not chosen.full and chosen.tests == ()
    assert chosen.always == ("tests/meta", "tests/domain/test_domain_purity.py")
    assert chosen.reasons == ("nothing changed",)


def test_an_always_path_that_is_gone_is_dropped_not_passed_to_pytest() -> None:
    config = ImpactConfig(always_paths=("tests/meta", "tests/vanished"))
    assert select(config=config).always == ("tests/meta",)


def test_the_always_paths_can_be_left_out_for_the_editor_hook_form() -> None:
    selector = ImpactSelector(CONFIG, FakeView())
    chosen = selector.select(
        [FileChange("src/vibey/domain/engine/b.py", "M")], MAP, base="b", always=False
    )
    assert chosen.always == () and chosen.tests == ("tests/domain/test_ab.py",)


# ------------------------------------------------------------------ (d) a test file selects itself


def test_a_changed_test_file_selects_itself() -> None:
    chosen = select(("M", "tests/domain/test_a.py"), ("A", "tests/domain/test_a.py"))
    assert not chosen.full and chosen.tests == ("tests/domain/test_a.py",)
    assert chosen.reasons[0] == "tests/domain/test_a.py: a changed test file selects itself"


def test_a_deleted_test_file_selects_nothing() -> None:
    chosen = select(("D", "tests/domain/test_gone.py"))
    assert not chosen.full and chosen.tests == ()
    assert chosen.reasons == ("tests/domain/test_gone.py: a deleted test file selects nothing",)


def test_a_test_file_outside_the_suite_the_map_covers_selects_full() -> None:
    chosen = select(("M", "examples/demo/test_x.py"))
    assert chosen.full
    assert chosen.reasons == (
        "examples/demo/test_x.py: a test file outside the suite the map covers",
    )


# ------------------------------------------------------------------ (e) a deleted source file


def test_a_deleted_source_file_selects_the_tests_that_covered_it() -> None:
    chosen = select(("D", "src/vibey/domain/engine/b.py"))
    assert not chosen.full and chosen.tests == ("tests/domain/test_ab.py",)
    assert chosen.reasons == (
        "src/vibey/domain/engine/b.py: deleted; its 1 covering test file(s) selected",
    )


def test_a_deleted_source_file_the_map_never_saw_selects_full() -> None:
    chosen = select(("D", "src/vibey/domain/engine/never.py"))
    assert chosen.full
    assert chosen.reasons == (
        "src/vibey/domain/engine/never.py: a source file the map has never seen",
    )


# ------------------------------------------------------------------ new files and inert files


def test_a_new_source_file_selects_the_tests_whose_text_names_it() -> None:
    chosen = select(("A", "src/vibey/domain/engine/new_mod.py"))
    assert not chosen.full and chosen.tests == ("tests/domain/test_docs.py",)
    assert chosen.reasons == (
        "src/vibey/domain/engine/new_mod.py: a new file; 1 test file(s) name it",
    )


def test_a_new_package_init_is_named_by_its_package() -> None:
    files = {**FILES, "tests/domain/test_pkg.py": "import vibey.fresh\n"}
    chosen = select(("A", "src/vibey/fresh/__init__.py"), files=files)
    assert chosen.tests == ("tests/domain/test_pkg.py",)


def test_a_new_source_file_selects_full_when_the_policy_says_so() -> None:
    config = replace(CONFIG, new_source_is_full=True)
    chosen = select(("A", "src/vibey/domain/engine/new_mod.py"), config=config)
    assert chosen.full
    assert chosen.reasons == (
        "src/vibey/domain/engine/new_mod.py: a source file the map has never seen",
    )


def test_an_inert_file_selects_only_the_tests_that_name_it() -> None:
    chosen = select(("M", "docs/guide/start.md"))
    assert not chosen.full and chosen.tests == ("tests/domain/test_docs.py",)
    assert chosen.reasons == ("docs/guide/start.md: inert ('docs/**'); 1 test file(s) name it",)


def test_a_documentation_only_change_runs_the_guards_and_what_names_the_file() -> None:
    chosen = select(("M", "README.md"), ("M", "changelog.d/x.fix.md"))
    assert not chosen.full and chosen.tests == ()
    assert chosen.always == ("tests/meta", "tests/domain/test_domain_purity.py")


def test_a_file_that_is_neither_source_test_nor_inert_selects_full() -> None:
    for path in ("src/vibey/domain/engine/data.json", "deploy/chart/values.yaml", "scripts/x.py"):
        chosen = select(("M", path))
        assert chosen.full, path
        assert chosen.reasons == (
            f"{path}: not source, test or declared inert, so what it affects is unknown",
        )


# ------------------------------------------------------------------ the rest of the output


def test_a_mapped_test_file_that_no_longer_exists_is_dropped_and_said() -> None:
    impact = ImpactMap(
        COMMIT,
        False,
        "t",
        {"src/vibey/domain/engine/a.py": ("tests/gone.py", "tests/domain/test_a.py")},
        {},
    )
    chosen = select(("M", "src/vibey/domain/engine/a.py"), impact=impact)
    assert chosen.tests == ("tests/domain/test_a.py",)
    assert "1 mapped test file(s) no longer exist" in chosen.reasons


def test_the_reasons_are_capped_and_the_cap_never_changes_the_decision() -> None:
    paths = [f"docs/d{i}.md" for i in range(25)]
    chosen = select(*[("M", p) for p in paths])
    assert not chosen.full and len(chosen.reasons) == 21
    assert chosen.reasons[-1] == "and 5 more"
    wide = select(*[("M", f"deploy/{i}.yaml") for i in range(22)])
    assert wide.full and wide.reasons[-1] == "and 2 more"


def test_the_selection_reports_itself_as_json() -> None:
    chosen = select(("M", "src/vibey/domain/engine/b.py"))
    assert chosen.as_json() == {
        "full": False,
        "reasons": ["src/vibey/domain/engine/b.py: its 1 covering test file(s) selected"],
        "tests": ["tests/domain/test_ab.py"],
        "always": ["tests/meta", "tests/domain/test_domain_purity.py"],
        "targets": [
            "tests/domain/test_ab.py",
            "tests/domain/test_domain_purity.py",
            "tests/meta",
        ],
        "changed": ["src/vibey/domain/engine/b.py"],
        "map_commit": COMMIT,
        "base": "origin/develop",
    }


def test_the_full_selection_names_its_reasons_and_nothing_else() -> None:
    chosen = ImpactSelector(CONFIG, FakeView()).full("a", "b", base="main")
    assert chosen == Selection(full=True, reasons=("a", "b"), base="main")


def test_the_classes_satisfy_their_ports() -> None:
    selector = ImpactSelector(CONFIG, FakeView())
    assert isinstance(selector, ImpactSelectorInterface)
    assert isinstance(FakeView(), RepoViewInterface)
    assert isinstance(
        ImpactPlanner(
            root=Path("."), config=CONFIG, view=FakeView(), store=FakeStore(MAP), selector=selector
        ),
        ImpactPlannerInterface,
    )


# ------------------------------------------------------------------ the planner never raises


class FakeStore(ImpactMapStoreInterface):
    def __init__(self, impact: ImpactMap | None, problem: str = "") -> None:
        self.impact = impact
        self.problem = problem
        self.loaded: list[Path] = []

    def load(self, path: Path) -> ImpactMap:
        self.loaded.append(path)
        if self.impact is None:
            raise ImpactMapError(self.problem)
        return self.impact

    def write(self, impact: ImpactMap, path: Path) -> None:  # pragma: no cover - not used here
        raise AssertionError("the planner never writes")

    def from_coverage(  # pragma: no cover - not used here
        self, data_file: Path, *, root: Path, commit: str, dirty: bool, returncode: int
    ) -> ImpactMap:
        raise AssertionError("the planner never reads coverage")


def planner(
    view: FakeView | None = None, store: FakeStore | None = None
) -> tuple[ImpactPlanner, FakeStore]:
    view = view or FakeView(changes=[FileChange("src/vibey/domain/engine/a.py", "M")])
    store = store or FakeStore(MAP)
    built = ImpactPlanner(
        root=Path("/work"),
        config=CONFIG,
        view=view,
        store=store,
        selector=ImpactSelector(CONFIG, view),
    )
    return built, store


def test_a_missing_or_unreadable_map_selects_full_and_says_why() -> None:
    built, store = planner(store=FakeStore(None, "no map at .vibey/test-impact.json"))
    chosen = built.plan(base="origin/develop")
    assert chosen.full and chosen.base == "origin/develop"
    assert chosen.reasons == ("no map at .vibey/test-impact.json",)
    assert store.loaded == [Path("/work/.vibey/test-impact.json")]


def test_a_diff_that_cannot_be_computed_selects_full() -> None:
    built, _ = planner(FakeView(fail="git merge-base failed (128): bad revision"))
    chosen = built.plan(base="nope")
    assert chosen.full and chosen.reasons == ("git merge-base failed (128): bad revision",)


def test_the_planner_selects_from_the_diff() -> None:
    built, _ = planner()
    chosen = built.plan(base="origin/develop")
    assert chosen.tests == ("tests/domain/test_a.py", "tests/domain/test_ab.py")


def test_explicit_files_select_only_for_those_files_and_skip_the_guards() -> None:
    view = FakeView(
        changes=[
            FileChange("src/vibey/domain/engine/a.py", "M"),
            FileChange("src/vibey/domain/engine/b.py", "M"),
        ]
    )
    built, _ = planner(view)
    chosen = built.plan(
        base="origin/develop", only=["/work/src/vibey/domain/engine/b.py"], always=False
    )
    assert chosen.tests == ("tests/domain/test_ab.py",)
    assert chosen.always == () and chosen.changed == ("src/vibey/domain/engine/b.py",)


def test_an_explicit_file_without_a_diff_is_modified_and_a_missing_one_is_deleted() -> None:
    view = FakeView(changes=[])
    built, _ = planner(view)
    chosen = built.plan(
        base="b", only=["src/vibey/domain/engine/b.py", "src/vibey/domain/engine/gone.py"]
    )
    assert chosen.full  # the missing file is not in the map
    deleted = built.plan(base="b", only=["src/vibey/domain/engine/b.py"])
    assert deleted.tests == ("tests/domain/test_ab.py",)


def test_an_explicit_file_that_is_new_keeps_its_added_status() -> None:
    view = FakeView(changes=[FileChange("src/vibey/domain/engine/new_mod.py", "A")])
    built, _ = planner(view)
    chosen = built.plan(base="b", only=["src/vibey/domain/engine/new_mod.py"], always=False)
    assert not chosen.full and chosen.tests == ("tests/domain/test_docs.py",)
