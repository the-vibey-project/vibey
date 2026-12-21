# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GateCheck:
    """One check of the gate ladder (`[gates.check.<id>]` in .vibey-gh.toml).

    `local` is the commands a hook runs, in order; `ci` names where CI runs it, as
    `<workflow>:<job>[:<step>]`; `precommit` is the pre-commit framework hook id that runs it;
    `hook` is a git hook file that does. A check with `after` runs once that check has
    finished; `stands_for` names lower-level checks this one runs inside it. a `stream` check shows its output live. `when` and `unless` are `ci-areas` globs over the changed paths.
    """

    id: str
    local: tuple[tuple[str, ...], ...] = ()
    ci: tuple[str, ...] = ()
    precommit: str = ""
    hook: str = ""
    after: str = ""
    when: tuple[str, ...] = ()
    unless: tuple[str, ...] = ()
    stands_for: tuple[str, ...] = ()
    stream: bool = False
