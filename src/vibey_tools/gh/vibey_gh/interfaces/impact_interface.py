# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The seams for the affected-tests map and the selection built on it (vibey ADR-0016).

`vibey_gh.impact_*` supplies every class declared here. The nouns (a changed file, the map,
a selection, the declared policy) sit beside the ports, as `AreaDecision` does for
`ci-areas`, so a reader of a job output or a test double needs nothing from the
implementation.

The rule behind all of it is FAIL SAFE, the stance of `ci-areas`: a doubt selects the FULL
suite and never a narrower one. Nothing here skips a check; it only decides which tests a
change can affect, and says why.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

MAP_SCHEMA = 1


@dataclass(frozen=True)
class FileChange:
    """One changed path and what happened to it: `A`dded, `M`odified or `D`eleted."""

    path: str
    status: str


@dataclass(frozen=True)
class ImpactConfig:
    """The declared selection policy (`.github/test-impact.toml`).

    Every value is a key, so an adopter with another layout changes a file, not the code.
    Globs follow `ci-areas`: `*` is anything but `/`, `**` crosses `/`, anchored to the path.
    """

    map_path: str = ".vibey/test-impact.json"
    source_roots: tuple[str, ...] = ("src",)
    test_paths: tuple[str, ...] = ("tests/**",)
    test_file_globs: tuple[str, ...] = ("test_*.py", "*_test.py")
    full_paths: tuple[str, ...] = (
        "**/conftest.py",
        "**/pyproject.toml",
        "uv.lock",
        ".coveragerc",
        ".pre-commit-config.yaml",
        ".github/**",
    )
    always_paths: tuple[str, ...] = ()
    inert_paths: tuple[str, ...] = ("docs/**", "**/*.md", "changelog.d/**")
    default_base: str = "origin/develop"
    new_source_is_full: bool = False
    run_args: tuple[str, ...] = ("-p", "no:cacheprovider")


@dataclass(frozen=True)
class ImpactMap:
    """Which test files execute which source file, and the commit the answer is about.

    `sources` is what the instrumented run saw (coverage dynamic contexts); `imports` is what
    the test files import by name, which closes the one gap contexts have: a line that only
    runs while a module is imported belongs to no test. A file is KNOWN when either names it.
    """

    commit: str
    dirty: bool
    built_at: str
    sources: Mapping[str, tuple[str, ...]]
    imports: Mapping[str, tuple[str, ...]]
    pytest_returncode: int = 0
    schema: int = MAP_SCHEMA

    def known(self, path: str) -> bool:
        return path in self.sources or path in self.imports

    def tests_for(self, path: str) -> tuple[str, ...]:
        return tuple(sorted({*self.sources.get(path, ()), *self.imports.get(path, ())}))


@dataclass(frozen=True)
class Selection:
    """The tests a change can affect. `full` is the answer to any doubt, with `reasons`.

    `tests` are the test files the map ties to the change, `always` the ones every selection
    carries (`tests/meta`, the architecture guards). A full selection names neither: it is the
    whole suite.
    """

    full: bool
    reasons: tuple[str, ...]
    tests: tuple[str, ...] = ()
    always: tuple[str, ...] = ()
    changed: tuple[str, ...] = ()
    map_commit: str = ""
    base: str = ""

    @property
    def targets(self) -> tuple[str, ...]:
        return tuple(sorted({*self.tests, *self.always}))

    def as_json(self) -> dict[str, object]:
        return {
            "full": self.full,
            "reasons": list(self.reasons),
            "tests": list(self.tests),
            "always": list(self.always),
            "targets": list(self.targets),
            "changed": list(self.changed),
            "map_commit": self.map_commit,
            "base": self.base,
        }


@dataclass(frozen=True)
class ImpactReport:
    """What `cover-changed` found, in the form `--json` prints."""

    ok: bool
    uncovered: tuple[Mapping[str, object], ...] = ()
    checked: tuple[str, ...] = ()
    unmeasured: tuple[str, ...] = ()
    lines: int = 0
    branches: int = 0
    selection: Selection | None = None
    message: str = ""
    extra: Mapping[str, object] = field(default_factory=dict)


class GitError(RuntimeError):
    """A git command the decision depends on did not succeed."""


class ImpactMapError(ValueError):
    """The map is missing, unreadable, from another schema or from an untrusted build."""


@runtime_checkable
class RepoViewInterface(Protocol):
    """The repository as the selection sees it: commits, changes and test sources."""

    def head(self) -> str:
        """The commit `HEAD` names; raises `GitError`."""
        ...

    def is_dirty(self) -> bool:
        """True when tracked files differ from `HEAD` or untracked files are present."""
        ...

    def is_ancestor(self, commit: str, of: str) -> bool:
        """True when `commit` is `of` or reachable from it; False when it cannot be told."""
        ...

    def changes(self, base: str) -> list[FileChange]:
        """The files that differ between the merge base of `base` and the working tree,
        untracked files included; raises `GitError`."""
        ...

    def changed_lines(self, base: str) -> dict[str, frozenset[int]]:
        """Per file, the new-side line numbers added or modified since the merge base,
        read from `git diff -U0`; an untracked file is every line; raises `GitError`."""
        ...

    def tracked(self, *suffixes: str) -> list[str]:
        """Tracked paths ending in any of `suffixes`, repository-relative."""
        ...

    def read(self, path: str) -> str:
        """A tracked file's text; an unreadable one reads as empty (it cannot name a path)."""
        ...

    def relative(self, path: str) -> str:
        """`path` as a repository-relative, `/`-separated path; one outside the clone is
        returned as given, and so matches nothing."""
        ...

    def exists(self, path: str) -> bool:
        """True when `path` exists in the working tree (a file or a directory)."""
        ...


@runtime_checkable
class ImpactMapStoreInterface(Protocol):
    """Reads, validates and writes the map."""

    def load(self, path: Path) -> ImpactMap:
        """The map at `path`; raises `ImpactMapError` for anything short of a trusted one."""
        ...

    def write(self, impact: ImpactMap, path: Path) -> None:
        """Write the map atomically."""
        ...

    def from_coverage(
        self, data_file: Path, *, root: Path, commit: str, dirty: bool, returncode: int
    ) -> ImpactMap:
        """Fold a coverage data file recorded with `--cov-context=test` into a map."""
        ...


@runtime_checkable
class ImpactSelectorInterface(Protocol):
    """Turns a change set and a map into a `Selection`; every doubt is `full`."""

    def select(
        self, changes: Sequence[FileChange], impact: ImpactMap, *, base: str, always: bool = True
    ) -> Selection:
        """The tests `changes` can affect, or the full suite with the reasons why."""
        ...

    def full(self, *reasons: str, base: str = "") -> Selection:
        """The full-suite selection, with the reasons given."""
        ...


@runtime_checkable
class ImpactPlannerInterface(Protocol):
    """Loads everything a decision needs and never raises: a failure is a full selection."""

    def plan(
        self, *, base: str, only: Sequence[str] | None = None, always: bool = True
    ) -> Selection:
        """The selection for the diff against `base` (or for the files `only` names)."""
        ...


@runtime_checkable
class ImpactCommandInterface(Protocol):
    """`test-impact build` and `test-impact select`."""

    def build(self, *, extra_args: Sequence[str] = (), from_data: Path | None = None) -> int:
        """Run the suite once with contexts and write the map; 0 on success. With `from_data`,
        fold an existing coverage data file into the map and run nothing."""
        ...

    def select(self, *, base: str, fmt: str) -> int:
        """Print the selection for `base`; always 0, a doubt prints FULL."""
        ...


@runtime_checkable
class CoverChangedCommandInterface(Protocol):
    """`cover-changed`: run the affected tests and report changed lines nothing covers."""

    def run(
        self,
        *,
        base: str,
        files: Sequence[str] | None,
        fmt: str,
        run_selection: bool = False,
    ) -> int:
        """0 when every changed executable line and branch is covered, 1 when not, 2 when
        the check itself could not be made. `run_selection`: with no changed source line to
        judge, still run the selected tests and fail when they fail."""
        ...
