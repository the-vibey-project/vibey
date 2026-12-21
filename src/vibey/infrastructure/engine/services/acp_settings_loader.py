# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[acp]` read from `vibey.toml`, bounded key by key (SP-ACP, ADR-0018).

Mirrors `SupervisorSettingsLoader`: every key is optional and its default is
`AcpSettings`'s, and an unknown key or a value of the wrong type or outside its bound is
refused by name as a `ConfigError` instead of ignored, so a typo never silently reverts a
setting to its default. Declared by `interfaces/acp_settings_loader_interface.py`.

`vibey acp` reads with `load_trusted`: the user's own `vibey.toml` (their configuration folder)
holds the powers, and the project's -- the folder the editor opened, which may be a repository
someone else wrote -- can only narrow them (`AcpSettingsTrust`, ADR-0101). Both files are checked
in full, so a mistake in either is still refused by name.
"""

from __future__ import annotations

import functools
import math
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Final

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.invalid_acp_settings import InvalidAcpSettings
from vibey.domain.engine.models.settings import Settings
from vibey.domain.engine.services.acp_settings import AcpSettings
from vibey.domain.engine.services.acp_settings_trust import AcpSettingsTrust
from vibey.domain.engine.services.interfaces.acp_settings_trust_interface import (
    AcpSettingsTrustInterface,
)
from vibey.infrastructure.engine.services.interfaces.acp_settings_loader_interface import (
    AcpSettingsLoaderInterface,
)


class AcpSettingsLoader(AcpSettingsLoaderInterface):
    """Declared by `interfaces/acp_settings_loader_interface.py`."""

    _BOOLEANS: Final = ("auto_bootstrap", "auto_connect", "auto_services", "live_between_turns")

    _STRINGS: Final = ("service_workdir",)

    _CHOICES: Final[Mapping[str, tuple[str, ...]]] = {
        "install_postgres": Settings.INSTALL_POSTGRES_CHOICES,
        "searxng": Settings.SEARXNG_CHOICES,
        "restart": Settings.RESTART_POLICIES,
    }

    _SUBSETS: Final[Mapping[str, tuple[str, ...]]] = {
        "services": Settings.KNOWN_SERVICES,
        "modes": Settings.KNOWN_MODES,
    }

    _STRING_LISTS: Final = ("reject_words",)

    _KNOWN: Final = frozenset(
        {
            *_BOOLEANS,
            *_STRINGS,
            *Settings.INTEGER_MINIMA,
            *Settings.FLOAT_MINIMA,
            *_CHOICES,
            *_SUBSETS,
            *_STRING_LISTS,
            "default_mode",
        }
    )

    _TABLE_SOURCE: Final = "vibey.toml"

    """The source a refusal names when the table arrives as a mapping and not from a file."""

    def __init__(self, trust: AcpSettingsTrustInterface | None = None) -> None:
        self._trust = trust or AcpSettingsTrust()

    def load_trusted(self, user: Path, project: Path) -> AcpSettings:
        mine = self.load(user)
        if not project.exists() or project.resolve() == user.resolve():
            return mine
        keys = frozenset(self._table(project))
        checked_82: AcpSettings = self._trust.merge(mine, self.load(project), keys)
        return checked_82

    def load(self, path: Path) -> AcpSettings:
        if not path.exists():
            return AcpSettings()
        return self._build(self._table(path), str(path))

    def hub_settings(self, path: Path) -> AcpSettings:
        """Only the keys the hub reads (`HUB_KEYS`), each checked; every other key -- the
        editor's -- is left unread, so a mistake in one never stops `vibey serve`."""
        if not path.exists():
            return AcpSettings()
        section = self._table(path)
        return self._build(
            {key: section[key] for key in Settings.HUB_KEYS if key in section}, str(path)
        )

    @staticmethod
    def _table(path: Path) -> Mapping[str, object]:
        try:
            with path.open("rb") as handle:
                document = tomllib.load(handle)
        except OSError as exc:
            raise ConfigError(str(path), f"cannot be read: {exc}") from exc
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(str(path), f"is not valid TOML: {exc}") from exc
        section = document.get("acp", {})
        if not isinstance(section, Mapping):
            raise ConfigError(str(path), "[acp] must be a table")
        return section

    def from_mapping(self, section: Mapping[str, object]) -> AcpSettings:
        return self._build(section, AcpSettingsLoader._TABLE_SOURCE)

    def _build(self, section: Mapping[str, object], source: str) -> AcpSettings:
        unknown = sorted(set(section) - AcpSettingsLoader._KNOWN)
        if len(unknown) == 1:
            raise ConfigError(source, f"[acp] {unknown[0]} is not a known key")
        if unknown:
            raise ConfigError(source, f"[acp] {', '.join(unknown)} are not known keys")
        kwargs: dict[str, object] = {}
        for key, value in section.items():
            kwargs[key] = self._value(key, value, source)
        try:
            # kwargs is keyed by names _KNOWN admits and valued by the per-key checks above;
            # mypy cannot see through the table, so the unpacking is typed loosely.
            return AcpSettings(**kwargs)  # type: ignore[arg-type]
        except InvalidAcpSettings as exc:
            raise ConfigError(source, f"[acp] {exc}") from exc

    def _value(self, key: str, value: object, source: str) -> object:
        if key in AcpSettingsLoader._BOOLEANS:
            return self._boolean(key, value, source)
        if key in AcpSettingsLoader._STRINGS or key == "default_mode":
            return self._string(key, value, source)
        if key in Settings.INTEGER_MINIMA:
            return self._integer(key, value, Settings.INTEGER_MINIMA[key], source)
        if key in Settings.FLOAT_MINIMA:
            return self._float(key, value, Settings.FLOAT_MINIMA[key], source)
        if key in AcpSettingsLoader._CHOICES:
            return self._choice(key, value, AcpSettingsLoader._CHOICES[key], source)
        if key in AcpSettingsLoader._SUBSETS:
            return self._subset(key, value, AcpSettingsLoader._SUBSETS[key], source)
        return self._reject_words(key, value, source)

    @staticmethod
    def _boolean(key: str, value: object, source: str) -> bool:
        if not isinstance(value, bool):
            raise ConfigError(source, f"[acp] {key} must be a boolean")
        return value

    @staticmethod
    def _string(key: str, value: object, source: str) -> str:
        if not isinstance(value, str):
            raise ConfigError(source, f"[acp] {key} must be a string")
        return value

    @staticmethod
    def _integer(key: str, value: object, minimum: int, source: str) -> int:
        # bool is an int subclass; an integer key never accepts true/false.
        if not isinstance(value, int) or isinstance(value, bool):
            raise ConfigError(source, f"[acp] {key} must be an integer")
        if value < minimum:
            raise ConfigError(source, f"[acp] {key} must be at least {minimum}, not {value}")
        if key in Settings.INTEGER_MAXIMA and value > Settings.INTEGER_MAXIMA[key]:
            raise ConfigError(
                source, f"[acp] {key} must be at most {Settings.INTEGER_MAXIMA[key]}, not {value}"
            )
        return value

    @staticmethod
    def _float(key: str, value: object, minimum: float, source: str) -> float:
        if not isinstance(value, int | float) or isinstance(value, bool):
            raise ConfigError(source, f"[acp] {key} must be a number")
        if not math.isfinite(value):
            raise ConfigError(source, f"[acp] {key} must be a finite number, not {value}")
        if value < minimum:
            raise ConfigError(source, f"[acp] {key} must be at least {minimum}, not {value}")
        return float(value)

    @staticmethod
    def _choice(key: str, value: object, choices: tuple[str, ...], source: str) -> str:
        if not isinstance(value, str) or value not in choices:
            raise ConfigError(source, f"[acp] {key} must be one of {', '.join(choices)}")
        return value

    @staticmethod
    def _words(key: str, value: object, source: str) -> tuple[str, ...]:
        if not isinstance(value, list) or not all(isinstance(word, str) for word in value):
            raise ConfigError(source, f"[acp] {key} must be a list of strings")
        return tuple(value)

    def _reject_words(self, key: str, value: object, source: str) -> tuple[str, ...]:
        words = tuple(word.strip().lower() for word in self._words(key, value, source))
        if not all(words):
            raise ConfigError(source, f"[acp] {key} must not contain an empty word")
        return words

    def _subset(
        self, key: str, value: object, known: tuple[str, ...], source: str
    ) -> tuple[str, ...]:
        items = self._words(key, value, source)
        outside = [item for item in items if item not in known]
        if outside or len(set(items)) != len(items):
            raise ConfigError(
                source, f"[acp] {key} must list each of {', '.join(known)} at most once"
            )
        if key == "modes" and not items:
            raise ConfigError(source, f"[acp] {key} must not be empty")
        return items

    @classmethod
    @functools.cache
    def acp_settings(cls) -> AcpSettingsLoader:
        return AcpSettingsLoader()

    """The loader `vibey serve` reads `[acp] sessions_max` and `session_events_max` with."""
