# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which PostgreSQL server the integration tier clones its databases from (#467).

In order: the DSN the parent process recorded for its workers, ``VIBEY_TEST_DATABASE_URL``,
a throwaway server from the ``pg-embedded`` extra when ``VIBEY_TEST_EMBEDDED_PG=1``, and
otherwise the local default.
"""

import getpass
import importlib
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_INHERITED = "_VIBEY_TEST_BASE_DSN"
_DECLARED = "VIBEY_TEST_DATABASE_URL"
_SWITCH = "VIBEY_TEST_EMBEDDED_PG"


@dataclass(frozen=True, slots=True)
class ResolvedDsn:
    """The base DSN, and where it came from (10.f)."""

    dsn: str
    source: str


class BaseDsn:
    """Resolves the base DSN over an injected environment.

    ``importer`` is the seam the tests substitute. Resolving starts the embedded server, so
    ``starts`` says whether this environment would, and a caller that must not start one
    (``pytest_configure``, before any integration test is selected) asks first.
    """

    def __init__(
        self,
        environ: Mapping[str, str],
        data_dir: Path,
        importer: Callable[[str], Any] = importlib.import_module,
    ) -> None:
        self._environ = environ
        self._data_dir = data_dir
        self._importer = importer

    @property
    def starts_embedded(self) -> bool:
        named = _INHERITED in self._environ or _DECLARED in self._environ
        return not named and self._environ.get(_SWITCH) == "1"

    def default(self) -> str:
        return f"postgresql://{getpass.getuser()}@localhost:5432/vibey_test"

    def resolve(self) -> ResolvedDsn:
        for name in (_INHERITED, _DECLARED):
            if name in self._environ:
                return ResolvedDsn(self._environ[name], name)
        if not self.starts_embedded:
            return ResolvedDsn(self.default(), "the local default")
        try:
            pgserver = self._importer("pgserver")
        except ImportError as error:
            raise RuntimeError(
                f"{_SWITCH}=1 needs the pg-embedded extra: "
                "uv sync --extra dev --extra pg-embedded (Python 3.12 only)"
            ) from error
        # Made here first: xdist workers race, and pgserver's own `mkdir` refuses a directory
        # another worker just made (FileExistsError). Its lock covers everything after that.
        self._data_dir.mkdir(parents=True, exist_ok=True)
        # "stop": the last process using the data directory stops the server; the data stays.
        server = pgserver.get_server(self._data_dir, cleanup_mode="stop")
        # The wheel ships one major, which may differ from ADR-0002's 17, so it is named.
        version = re.search(r"\d{5,}", server.psql("SHOW server_version_num;"))
        major = int(version.group()) // 10000 if version else "of an unread version"
        return ResolvedDsn(server.get_uri(), f"an embedded pgserver, PostgreSQL {major}")
