# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Sequence
from fnmatch import fnmatchcase

from vibey.infrastructure.gh.models.file_change import FileChange
from vibey.infrastructure.gh.models.impact_config import ImpactConfig
from vibey.infrastructure.gh.models.impact_select import ImpactSelect
from vibey.infrastructure.gh.services.ci_areas import CiAreas
from vibey.infrastructure.gh.services.impact_map import ImpactMap
from vibey.infrastructure.gh.services.interfaces.impact_selector_interface import (
    ImpactSelectorInterface,
)
from vibey.infrastructure.gh.services.interfaces.repo_view_interface import RepoViewInterface
from vibey.infrastructure.gh.services.selection import Selection


class ImpactSelector(ImpactSelectorInterface):
    """Implements `ImpactSelectorInterface` over a declared policy and a view of the clone."""

    def __init__(self, config: ImpactConfig, view: RepoViewInterface) -> None:
        self._config = config
        self._view = view
        self._full = self._compiled(config.full_paths)
        self._tests = self._compiled(config.test_paths)
        self._inert = self._compiled(config.inert_paths)
        self._roots = tuple(f"{root.rstrip('/')}/" for root in config.source_roots)
        self._texts: dict[str, str] | None = None

    @staticmethod
    def _compiled(globs: Sequence[str]) -> tuple[tuple[str, re.Pattern[str]], ...]:
        return tuple((glob, CiAreas.glob(glob)) for glob in globs)

    @staticmethod
    def _first(rules: tuple[tuple[str, re.Pattern[str]], ...], path: str) -> str | None:
        return next((glob for glob, regex in rules if regex.fullmatch(path)), None)

    # ------------------------------------------------------------------ the decision

    def full(self, *reasons: str, base: str = "") -> Selection:
        return Selection(full=True, reasons=self._capped(reasons), base=base)

    def select(
        self, changes: Sequence[FileChange], impact: ImpactMap, *, base: str, always: bool = True
    ) -> Selection:
        paths = tuple(change.path for change in changes)
        stale = self._stale(impact, base)
        if stale:
            return self.full(stale, base=base)
        tests: set[str] = set()
        notes: list[str] = []
        full: list[str] = []
        for change in changes:
            self._classify(change, impact, tests, notes, full)
        if full:
            return Selection(
                True, self._capped(full), changed=paths, base=base, map_commit=impact.commit
            )
        mapped = sorted(tests)
        present = tuple(path for path in mapped if self._view.exists(path))
        if len(present) != len(mapped):
            notes.append(f"{len(mapped) - len(present)} mapped test file(s) no longer exist")
        if not changes:
            notes.append("nothing changed")
        return Selection(
            full=False,
            reasons=self._capped(notes),
            tests=present,
            always=self._always() if always else (),
            changed=paths,
            map_commit=impact.commit,
            base=base,
        )

    def _stale(self, impact: ImpactMap, base: str) -> str:
        if impact.dirty:
            return "the map was built from a working tree with uncommitted changes"
        if not self._view.is_ancestor(impact.commit, base):
            return f"the map was built at {impact.commit[:9]}, which is not an ancestor of {base}"
        return ""

    def _always(self) -> tuple[str, ...]:
        return tuple(path for path in self._config.always_paths if self._view.exists(path))

    @staticmethod
    def _capped(reasons: Sequence[str]) -> tuple[str, ...]:
        if len(reasons) <= ImpactSelect._REASON_CAP:
            return tuple(reasons)
        return (
            *reasons[: ImpactSelect._REASON_CAP],
            f"and {len(reasons) - ImpactSelect._REASON_CAP} more",
        )

    # ------------------------------------------------------------------ one changed path

    def _classify(
        self,
        change: FileChange,
        impact: ImpactMap,
        tests: set[str],
        notes: list[str],
        full: list[str],
    ) -> None:
        path = change.path
        rule = self._first(self._full, path)
        if rule is not None:
            full.append(f"{path}: matches the full rule {rule!r}")
            return
        name = path.rsplit("/", 1)[-1]
        in_tests = self._first(self._tests, path) is not None
        if name.endswith(".py") and any(fnmatchcase(name, g) for g in self._config.test_file_globs):
            self._test_file(change, in_tests, tests, notes, full)
        elif in_tests:
            full.append(f"{path}: a helper, fixture or data file the tests may import")
        elif name.endswith(".py") and path.startswith(self._roots):
            self._source(change, impact, tests, notes, full)
        else:
            self._other(path, tests, notes, full)

    @staticmethod
    def _test_file(
        change: FileChange, in_tests: bool, tests: set[str], notes: list[str], full: list[str]
    ) -> None:
        if not in_tests:
            full.append(f"{change.path}: a test file outside the suite the map covers")
        elif change.status == "D":
            notes.append(f"{change.path}: a deleted test file selects nothing")
        else:
            tests.add(change.path)
            notes.append(f"{change.path}: a changed test file selects itself")

    def _source(
        self,
        change: FileChange,
        impact: ImpactMap,
        tests: set[str],
        notes: list[str],
        full: list[str],
    ) -> None:
        path = change.path
        if impact.known(path):
            chosen = impact.tests_for(path)
            tests.update(chosen)
            kind = "deleted; its" if change.status == "D" else "its"
            notes.append(f"{path}: {kind} {len(chosen)} covering test file(s) selected")
        elif change.status == "A" and not self._config.new_source_is_full:
            named = self._referencing(path)
            tests.update(named)
            notes.append(f"{path}: a new file; {len(named)} test file(s) name it")
        else:
            full.append(f"{path}: a source file the map has never seen")

    def _other(self, path: str, tests: set[str], notes: list[str], full: list[str]) -> None:
        rule = self._first(self._inert, path)
        if rule is None:
            full.append(
                f"{path}: not source, test or declared inert, so what it affects is unknown"
            )
            return
        named = self._referencing(path)
        tests.update(named)
        notes.append(f"{path}: inert ({rule!r}); {len(named)} test file(s) name it")

    # ------------------------------------------------------------------ text references

    def _referencing(self, path: str) -> set[str]:
        """The test files whose text names `path`: a file no line coverage can see (a doc, a
        template) or a module no test imported yet is still tied to the tests that mention it."""
        needles = {path}
        if path.endswith(".py"):
            root = next(root for root in self._roots if path.startswith(root))
            needles.add(path[len(root) : -len(".py")].replace("/", ".").removesuffix(".__init__"))
        else:
            needles.add(path.rsplit("/", 1)[-1])
        return {
            test for test, text in self._test_texts().items() if any(n in text for n in needles)
        }

    def _test_texts(self) -> dict[str, str]:
        if self._texts is None:
            self._texts = {
                test: self._view.read(test)
                for test in self._view.tracked(".py")
                if self._first(self._tests, test) is not None
                and any(
                    fnmatchcase(test.rsplit("/", 1)[-1], g) for g in self._config.test_file_globs
                )
            }
        return self._texts
