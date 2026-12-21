# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Iterable

from vibey.infrastructure.engine.services.interfaces.environment_allow_list_interface import (
    EnvironmentAllowListInterface,
)
from vibey.infrastructure.engine.services.interfaces.forbidden_environment_interface import (
    ForbiddenEnvironmentInterface,
)


class EnvironmentAllowList(EnvironmentAllowListInterface):
    """The names and prefixes a child may receive, under a rule nothing can widen.

    An entry ending in `*` names a prefix (`CLAUDELOOP_*`); anything else is an exact
    name. Every entry is checked against `forbidden` on construction, so a list that
    could admit vibey's own DSN never exists. Declared by
    `interfaces/child_environment_interface.py`.
    """

    __slots__ = ("_forbidden", "_names", "_prefixes")

    def __init__(
        self,
        names: Iterable[str] = (),
        prefixes: Iterable[str] = (),
        *,
        forbidden: ForbiddenEnvironmentInterface | None = None,
        where: str = "environment allow-list",
    ) -> None:
        from vibey.infrastructure.engine.services.child_environment import ChildEnvironment

        if forbidden is None:
            forbidden = ChildEnvironment.model_session_forbidden()
        self._names = tuple(dict.fromkeys(names))
        self._prefixes = tuple(dict.fromkeys(prefixes))
        self._forbidden = forbidden
        for name in self._names:
            if not ChildEnvironment._NAME.fullmatch(name):
                raise ValueError(f"{where}: {name!r} is not an environment variable name")
            if forbidden.forbids(name):
                raise ValueError(f"{where}: {forbidden.refusal(name)}")
        for prefix in self._prefixes:
            if not ChildEnvironment._PREFIX_BODY.fullmatch(prefix):
                raise ValueError(f"{where}: {prefix + '*'!r} is not an environment variable name")
            if forbidden.forbids_prefix(prefix):
                raise ValueError(f"{where}: {forbidden.refusal(prefix + '*')}")

    @classmethod
    def parse(
        cls,
        raw: object,
        *,
        where: str,
        forbidden: ForbiddenEnvironmentInterface | None = None,
    ) -> "EnvironmentAllowList":
        """Read a config value: a list of names, each prefix ending in `*`."""
        from vibey.infrastructure.engine.services.child_environment import ChildEnvironment

        if forbidden is None:
            forbidden = ChildEnvironment.model_session_forbidden()
        if not isinstance(raw, list | tuple) or not all(isinstance(e, str) for e in raw):
            raise ValueError(f"{where} must be a list of strings")
        names, prefixes = cls._split(raw, where=where)
        return cls(names, prefixes, forbidden=forbidden, where=where)

    @staticmethod
    def _split(entries: Iterable[str], *, where: str) -> tuple[list[str], list[str]]:
        names: list[str] = []
        prefixes: list[str] = []
        for entry in entries:
            if entry.endswith("*"):
                prefixes.append(entry[:-1])
            elif "*" in entry:
                raise ValueError(f"{where}: {entry!r} is not an environment variable name")
            else:
                names.append(entry)
        return names, prefixes

    @property
    def names(self) -> frozenset[str]:
        return frozenset(self._names)

    @property
    def prefixes(self) -> tuple[str, ...]:
        return self._prefixes

    @property
    def forbidden(self) -> ForbiddenEnvironmentInterface:
        return self._forbidden

    def entries(self) -> tuple[str, ...]:
        """Every entry as it would be declared: names, then prefixes with their `*`."""
        return (*self._names, *(prefix + "*" for prefix in self._prefixes))

    def admits(self, name: str) -> bool:
        if self._forbidden.forbids(name):
            return False
        return name in self._names or name.startswith(self._prefixes)

    def extended(
        self,
        entries: Iterable[str],
        *,
        forbidden: ForbiddenEnvironmentInterface | None = None,
        where: str = "environment allow-list",
    ) -> "EnvironmentAllowList":
        """This list plus `entries`, all of it checked again under `forbidden` (this
        list's own rule when None) -- so narrowing the rule can never smuggle through an
        entry the narrower rule refuses."""
        names, prefixes = self._split(entries, where=where)
        return EnvironmentAllowList(
            (*self._names, *names),
            (*self._prefixes, *prefixes),
            forbidden=self._forbidden if forbidden is None else forbidden,
            where=where,
        )
