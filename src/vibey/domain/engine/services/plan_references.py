# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.plan_references_interface import (
    PlanReferencesInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.services.plan_reference_checker import PlanReferenceChecker


class PlanReferences(PlanReferencesInterface):
    """A plan's verification may only run or read files something provides.

    Measured live on 2026-09-30 (project 893c4fc1, issue #963, a pure insertion into
    README.md): DECOMPOSE wrote an item verified by `python generate_toc.py > toc.txt` and
    `python anchor_verify.py README.md`. Neither script existed, and no item created them.
    The BUILD engine spent its turns searching for them and opening them (`No such file or
    directory`) until the turn cap -- four attempts, no deliverable. A plan that names a
    file nothing provides is unbuildable as written, and that is decidable before BUILD
    starts, from the plan and the checkout alone.

    The rule, small enough to explain from the record:

        every file an item's verification command executes or reads must already exist in
        the checkout, or be created by the item itself or an item it depends on (listed in
        its `files_touched_hint`), or be written by an earlier command of the same item.

    "Executes or reads" is recognised narrowly, so the check stays conservative: the script
    an interpreter runs (`python x.py`, `bash x.sh`, `node x.js` ...), a program named by a
    path (`./scripts/check.sh`), a pytest target (`pytest tests/test_x.py::test_a`), a
    sourced file, `cat`'s operands and an input redirection (`< x`). A bare command name is
    a PATH lookup, not a checkout file; an argument to a script is the script's business;
    anything with a variable, a glob or a home directory in it, an absolute path, or a path
    outside the checkout is left alone; and a command the shell grammar cannot split is
    skipped. A missed reference leaves the plan as it was before this check; a flagged one
    names the file, the command, and what would satisfy it.

    Its own dependencies count, not merely items listed earlier: an item branches from the
    integration branch, which holds only what its dependencies merged, so a file an
    unrelated earlier item creates is not in its worktree.
    """

    _INTERPRETERS: Final[Mapping[str, str]] = {
        "python": "-c",
        "python3": "-c",
        "pypy": "-c",
        "pypy3": "-c",
        "bash": "-c",
        "sh": "-c",
        "zsh": "-c",
        "dash": "-c",
        "ksh": "-c",
        "node": "-e",
        "ruby": "-e",
        "perl": "-e",
    }

    _VALUED_OPTIONS: Final[frozenset[str]] = frozenset({"-W", "-X", "-o", "-O"})

    _PYTEST_VALUED: Final[frozenset[str]] = frozenset(
        {"-k", "-m", "-p", "-c", "-o", "-W", "-n", "--rootdir", "--confcutdir", "--basetemp"}
    )

    _READERS: Final[frozenset[str]] = frozenset({"cat", "source", "."})

    _WRAPPERS: Final[frozenset[str]] = frozenset(
        {"env", "time", "exec", "command", "nice", "nohup"}
    )

    _RUNNERS: Final[frozenset[str]] = frozenset({"uv", "poetry", "pipenv", "pdm", "hatch"})

    _SEPARATOR_CHARACTERS: Final[frozenset[str]] = frozenset("();|&")

    _OUTPUT_REDIRECTS: Final[frozenset[str]] = frozenset({">", ">>", ">|", "&>", "&>>"})

    _UNRESOLVABLE: Final[frozenset[str]] = frozenset("$*?[{~`")

    _NON_PYTHON_SUFFIXES: Final[frozenset[str]] = frozenset(
        {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
    )

    """Files pytest cannot run: a plan that points it at one can never pass."""

    @classmethod
    @functools.cache
    def plan_reference_checker(cls) -> PlanReferenceChecker:
        from vibey.domain.engine.services.plan_reference_checker import PlanReferenceChecker

        return PlanReferenceChecker()

    """The checker every decomposition is judged by. Stateless."""
