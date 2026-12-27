# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a model-driven child process may see of the worker's environment.

Engine sessions and gate commands used to start from a copy of the worker's whole
environment with a few Python variables removed. `VIBEY_PG_URL` -- the queue and
ledger DSN -- went with it, into processes that run model-chosen shell commands
during unattended phases, where injected text can steer them. With the DSN a session
could UPDATE or DELETE queue rows directly, and nothing would record it.

A child's environment is now BUILT UP from an allow-list rather than cut down from a
copy: the system basics every process needs (`SYSTEM_ENVIRONMENT`), plus what the
caller declares for that child. A second rule sits under every allow-list and cannot
be configured away: vibey's own variables (and libpq's, which can carry the same
database without naming it) can never be put on one. A declaration that tries is
refused when the worker is built, rather than dropped silently.

Declared by `interfaces/child_environment_interface.py` (ADR-0016).
"""

from __future__ import annotations

import functools
import os
import re
from collections.abc import Mapping
from typing import TYPE_CHECKING

from vibey.domain.engine.models.session_web_state import SessionWebState
from vibey.infrastructure.engine.services.forbidden_environment import ForbiddenEnvironment
from vibey.infrastructure.engine.services.interfaces.child_environment_interface import (
    ChildEnvironmentInterface,
)
from vibey.infrastructure.engine.services.interfaces.environment_allow_list_interface import (
    EnvironmentAllowListInterface,
)
from vibey.infrastructure.engine.services.interfaces.orchestrator_python_env_interface import (
    OrchestratorPythonEnvInterface,
)
from vibey.infrastructure.engine.services.orchestrator_python_env import OrchestratorPythonEnv

if TYPE_CHECKING:
    from vibey.infrastructure.engine.services.environment_allow_list import EnvironmentAllowList


class ChildEnvironment(ChildEnvironmentInterface):
    """The one builder for a model-driven child process's environment.

    Reads the source (the live process environment by default) at `build()` time, keeps
    only what the allow-list admits, strips vibey's own Python environment from PATH
    unless told not to, and lays the caller's `overlay` over the result last. Declared
    by `interfaces/child_environment_interface.py`.
    """

    _NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

    _PREFIX_BODY = re.compile(r"[A-Za-z0-9_]*")

    _PYTHON_ENV = ("VIRTUAL_ENV", "VIRTUAL_ENV_PROMPT", "PYTHONHOME", "PYTHONPATH")

    # The test harness's route (ADR-0045 section 10): a mode and a number of seconds, which
    # vibey's own overlay sets and no allow-list may admit.
    HARNESS_ROUTING_VARIABLES = ("VIBEY_HARNESS_ROUTE", "VIBEY_HARNESS_WAIT_SECONDS")

    VIBEY_CREDENTIAL_ALIASES = ("BRAVE_SEARCH_API_KEY", "WEBSEARCH_BRAVE_API_KEY")

    WEB_SEARCH_SETTING_PREFIX = "WEBSEARCH_"

    VIBEY_WEB_SEARCH_SETTINGS = (WEB_SEARCH_SETTING_PREFIX, *VIBEY_CREDENTIAL_ALIASES)

    @classmethod
    @functools.cache
    def gate_forbidden(cls) -> ForbiddenEnvironment:
        return ForbiddenEnvironment(
            prefixes=("VIBEY_", "PG", "GIT_", ChildEnvironment.WEB_SEARCH_SETTING_PREFIX),
            markers=ChildEnvironment.VIBEY_CREDENTIAL_ALIASES,
            web_settings=ChildEnvironment.VIBEY_WEB_SEARCH_SETTINGS,
        )

    @classmethod
    @functools.cache
    def model_session_forbidden(cls) -> ForbiddenEnvironment:
        return ForbiddenEnvironment(
            prefixes=("VIBEY_", "PG", ChildEnvironment.WEB_SEARCH_SETTING_PREFIX),
            markers=(
                "DSN",
                "DATABASE_URL",
                "PASSWORD",
                "PASSWD",
                *ChildEnvironment.VIBEY_CREDENTIAL_ALIASES,
            ),
            overlay_grants=(
                *sorted(SessionWebState.SESSION_WEB_VARIABLES),
                *ChildEnvironment.HARNESS_ROUTING_VARIABLES,
            ),
            web_settings=ChildEnvironment.VIBEY_WEB_SEARCH_SETTINGS,
        )

    @classmethod
    @functools.cache
    def system_environment(cls) -> EnvironmentAllowList:
        from vibey.infrastructure.engine.services.environment_allow_list import EnvironmentAllowList

        return EnvironmentAllowList(
            names=(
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
                # macOS: the text encoding CoreFoundation-based CLIs (the keychain helper an
                # engine CLI reads its login through) expect to inherit.
                "__CF_USER_TEXT_ENCODING",
            ),
            prefixes=("LC_",),
        )

    __slots__ = ("_allow", "_isolate_python_env", "_overlay", "_python_env", "_source")

    def __init__(
        self,
        allow: EnvironmentAllowListInterface,
        *,
        python_env: OrchestratorPythonEnvInterface | None = None,
        isolate_python_env: bool = True,
        overlay: Mapping[str, str] | None = None,
        source: Mapping[str, str] | None = None,
    ) -> None:
        self._allow = allow
        self._python_env = OrchestratorPythonEnv() if python_env is None else python_env
        self._isolate_python_env = isolate_python_env
        self._overlay = dict(overlay or {})
        # The overlay is vibey's own values (a local runner's endpoint), not passthrough -- but
        # the rule under the allow-list binds it too, save the names it grants an overlay alone.
        for name in self._overlay:
            if allow.forbidden.forbids(name) and not allow.forbidden.grants_overlay(name):
                raise ValueError(f"{name} can never be passed to a child process")
        self._source = source

    @property
    def allow_list(self) -> EnvironmentAllowListInterface:
        return self._allow

    def build(self) -> dict[str, str]:
        source = os.environ if self._source is None else self._source
        env = {name: value for name, value in source.items() if self._allow.admits(name)}
        if self._isolate_python_env:
            env = self.without_python_env(env, venv_prefixes=self._python_env.venv_prefixes())
        else:
            env.update(
                {name: source[name] for name in ChildEnvironment._PYTHON_ENV if name in source}
            )
        env.update(self._overlay)
        return env

    @staticmethod
    def without_python_env(
        env: Mapping[str, str], *, venv_prefixes: tuple[str | None, ...]
    ) -> dict[str, str]:
        """A copy of ``env`` with the orchestrator's Python environment removed.

        Engine sessions inheriting vibey's environment mutated it live, twice: with
        VIRTUAL_ENV set and vibey's .venv/bin first on PATH, a session's `pip install
        -e .` landed editable installs INSIDE vibey's own venv (shadowing modules for
        every later gate run and even downgrading vibey's dev tools), and its bare
        `pytest`/`python` resolved to vibey's interpreter.
        """
        isolated = dict(env)
        for key in ChildEnvironment._PYTHON_ENV:
            isolated.pop(key, None)
        prefixes = tuple(prefix for prefix in venv_prefixes if prefix)
        path = isolated.get("PATH")
        if prefixes and path:
            isolated["PATH"] = os.pathsep.join(
                part
                for part in path.split(os.pathsep)
                if not any(
                    part == prefix or part.startswith(prefix + os.sep) for prefix in prefixes
                )
            )
        return isolated
