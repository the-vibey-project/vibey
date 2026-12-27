# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from vibey.domain.claudeloop.models.backend_profile_error import BackendProfileError
from vibey.domain.claudeloop.models.backend_support import BackendSupport
from vibey.domain.claudeloop.services.backend_profile import BackendProfile
from vibey.domain.claudeloop.services.interfaces.backend_profile_interface import (
    BackendProfileInterface,
)
from vibey.infrastructure.claudeloop.models.claudeloop_backend import ClaudeloopBackend
from vibey.infrastructure.claudeloop.services.interfaces.backend_profile_loader_interface import (
    BackendProfileLoaderInterface,
)


class BackendProfileLoader(BackendProfileLoaderInterface):
    """Turns a config file's ``[profiles]`` table into validated BackendProfiles.

    Strict on purpose: an unknown key or a wrongly typed value is refused with the
    file it came from, because a profile silently ignoring ``base_url`` would send
    a run — and a paid key — to the wrong place.
    """

    def parse(self, table: object, *, source: str) -> Mapping[str, BackendProfileInterface]:
        if not isinstance(table, dict):
            raise BackendProfileError(f"[profiles] in {source} must be a table of tables")
        profiles: dict[str, BackendProfileInterface] = {}
        for name, body in table.items():
            profiles[str(name)] = self._profile(str(name), body, source=source)
        return profiles

    def select(
        self, profiles: Mapping[str, BackendProfileInterface], name: str | None
    ) -> BackendProfileInterface:
        key = (name or "").strip()
        if not key:
            return BackendProfile()
        if key in profiles:
            return profiles[key]
        if key == BackendSupport.DEFAULT_PROFILE_NAME:
            return BackendProfile()
        known = ", ".join(sorted(profiles)) or "none are defined"
        raise BackendProfileError(
            f"unknown profile {key!r} (defined: {known}). Add a [profiles.{key}] table "
            "to claudeloop.toml or ~/.config/claudeloop/config.toml."
        )

    def _profile(self, name: str, body: object, *, source: str) -> BackendProfile:
        where = f"[profiles.{name}] in {source}"
        if not isinstance(body, dict):
            raise BackendProfileError(f"{where} must be a table")
        kwargs: dict[str, Any] = {"name": name}
        for key, value in body.items():
            if key not in ClaudeloopBackend._KNOWN_KEYS:
                raise BackendProfileError(
                    f"{where}: unknown key {key!r}; known keys are {', '.join(sorted(ClaudeloopBackend._KNOWN_KEYS))}"
                )
            kwargs[key] = self._value(key, value, where=where)
        try:
            return BackendProfile(**kwargs)
        except BackendProfileError as exc:
            raise BackendProfileError(f"{exc} (in {source})") from exc

    def _value(self, key: str, value: object, *, where: str) -> object:
        if key in ClaudeloopBackend._STR_KEYS:
            if not isinstance(value, str):
                raise BackendProfileError(f"{where}: {key} must be a string, got {value!r}")
            return value
        if key in ClaudeloopBackend._INT_KEYS:
            if isinstance(value, bool) or not isinstance(value, int):
                raise BackendProfileError(f"{where}: {key} must be an integer, got {value!r}")
            return value
        if key in ClaudeloopBackend._BOOL_KEYS:
            if not isinstance(value, bool):
                raise BackendProfileError(f"{where}: {key} must be true or false, got {value!r}")
            return value
        return self._extra_env(value, where=where)

    def _extra_env(self, value: object, *, where: str) -> tuple[tuple[str, str], ...]:
        if not isinstance(value, dict):
            raise BackendProfileError(f"{where}: extra_env must be a table of NAME = value")
        pairs: list[tuple[str, str]] = []
        for env_name, env_value in value.items():
            if isinstance(env_value, bool) or not isinstance(env_value, (str, int)):
                raise BackendProfileError(
                    f"{where}: extra_env.{env_name} must be a string or integer, got {env_value!r}"
                )
            pairs.append((str(env_name), str(env_value)))
        return tuple(pairs)
