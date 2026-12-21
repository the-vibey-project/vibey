# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import Iterable, Mapping

from vibey.capabilities.runners.models.web_grant_names import WebGrantNames
from vibey.infrastructure.qwenloop.services.interfaces.shell_environment_interface import (
    ShellEnvironmentInterface,
)


class ShellEnvironment(ShellEnvironmentInterface):
    """What a model-chosen shell command may see of this process's environment.

    An allow-list, never a copy with a few names removed: the shell tool used to pass
    everything but names containing KEY or TOKEN, so vibey's queue and ledger DSN
    (`VIBEY_PG_URL`), libpq's `PGPASSWORD` and any `*_SECRET` reached commands a model
    chose. Consistent with vibey's own engine environment (vibey ADR-0055): the system
    basics below, plus whatever the caller declares in `extra` -- and never vibey's own
    variables, libpq's, or anything shaped like a credential, whoever declares it.
    Declared by `interfaces/tools_interface.py`.
    """

    SYSTEM_NAMES: frozenset[str] = frozenset(
        {
            "PATH",
            "HOME",
            "USER",
            "LOGNAME",
            "SHELL",
            "TMPDIR",
            "TMP",
            "TEMP",
            "LANG",
            "LANGUAGE",
            "TZ",
            "TERM",
            "COLORTERM",
            "NO_COLOR",
            "COLUMNS",
            "LINES",
            "SSL_CERT_FILE",
            "SSL_CERT_DIR",
            "REQUESTS_CA_BUNDLE",
            "CURL_CA_BUNDLE",
            "NODE_EXTRA_CA_CERTS",
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "NO_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "no_proxy",
            "all_proxy",
            "XDG_CONFIG_HOME",
            "XDG_CACHE_HOME",
            "XDG_DATA_HOME",
            "XDG_STATE_HOME",
            "XDG_RUNTIME_DIR",
            "__CF_USER_TEXT_ENCODING",
        }
    )
    SYSTEM_PREFIXES: tuple[str, ...] = ("LC_",)
    # The two names a session's `vibey search` and `vibey fetch` need to reach the hub with the
    # session's own web-only grant (SP-LOOPS Phase 6, R1): the hub's loopback address and the
    # path of the token file. Neither is a secret -- the token stays in its 0600 file -- so they
    # pass, exactly these two, although `VIBEY_` and `TOKEN` are forbidden for every other name.
    # No caller can widen this: `extra` is still checked against the forbidden rule. The pair is
    # the family's one list (`vibey.capabilities.runners.web_grant_names`), the same one a
    # local MCP server's `env_allow` may keep, which the `vibey-web` connector uses (R3).
    WEB_NAMES: frozenset[str] = WebGrantNames.WEB_GRANT_NAMES
    FORBIDDEN_PREFIXES: tuple[str, ...] = ("VIBEY_", "PG")
    FORBIDDEN_MARKERS: tuple[str, ...] = (
        "KEY",
        "TOKEN",
        "SECRET",
        "PASSWORD",
        "PASSWD",
        "CREDENTIAL",
        "DSN",
        "DATABASE_URL",
    )

    def __init__(
        self, source: Mapping[str, str] | None = None, *, extra: Iterable[str] = ()
    ) -> None:
        self._source = source
        self._extra = frozenset(extra)
        for name in self._extra:
            if self.forbids(name):
                raise ValueError(f"{name} can never be passed to a shell command")

    @classmethod
    def forbids(cls, name: str) -> bool:
        return name.startswith(cls.FORBIDDEN_PREFIXES) or any(
            marker in name for marker in cls.FORBIDDEN_MARKERS
        )

    def admits(self, name: str) -> bool:
        if name in self.WEB_NAMES:
            return True
        if self.forbids(name):
            return False
        return (
            name in self.SYSTEM_NAMES
            or name in self._extra
            or name.startswith(self.SYSTEM_PREFIXES)
        )

    def build(self) -> dict[str, str]:
        source = os.environ if self._source is None else self._source
        return {name: value for name, value in source.items() if self.admits(name)}
