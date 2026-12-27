# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import tomllib
from dataclasses import fields
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models._invalid import _Invalid
from vibey.infrastructure.gh.models.channel_error import ChannelError
from vibey.infrastructure.gh.models.probe import Probe
from vibey.infrastructure.gh.services.channel import Channel
from vibey.infrastructure.gh.services.channel_registry import ChannelRegistry
from vibey.infrastructure.gh.services.interfaces.channel_registry_loader_interface import (
    ChannelRegistryLoaderInterface,
)


class ChannelRegistryLoader(ChannelRegistryLoaderInterface):
    def load(self, path: Path) -> ChannelRegistry:
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
            raise ChannelError(f"{path}: {exc}") from exc
        try:
            return self._registry(path, data)
        except _Invalid as exc:
            raise ChannelError(f"{path}: {exc}") from exc

    def _registry(self, path: Path, data: dict[str, Any]) -> ChannelRegistry:
        self._top_level(data)
        raw = data.get("channel", [])
        if not isinstance(raw, list) or not all(isinstance(item, dict) for item in raw):
            raise _Invalid("channel must be an array of tables")
        seen: set[str] = set()
        channels = tuple(self._channel(i, table, seen) for i, table in enumerate(raw))
        return ChannelRegistry(
            source=path,
            repository=data["repository"],
            governance_url=data["governance_url"],
            governance_path=data["governance_path"],
            release_tag=data["release_tag"],
            release_url=data["release_url"],
            committer_name=data["committer_name"],
            committer_email=data["committer_email"],
            channels=channels,
        )

    @staticmethod
    def _top_level(data: dict[str, Any]) -> None:
        from vibey.infrastructure.gh.services.channels import Channels

        schema = data.get("schema")
        if type(schema) is not int or schema != Channels.SCHEMA:
            raise _Invalid("schema must be 1")
        repository = data.get("repository")
        if not isinstance(repository, str) or not Channels._REPOSITORY.fullmatch(repository):
            raise _Invalid("repository must be owner/name")
        for key in ("governance_url", "release_url"):
            value = data.get(key)
            if not isinstance(value, str) or not value.startswith("https://"):
                raise _Invalid(f"{key} must be an https:// URL")
        for key in ("release_tag", "release_url"):
            if "{version}" not in data[key]:
                raise _Invalid(f"{key} must contain {{version}}")
        for key in ("governance_path", "committer_name", "committer_email"):
            value = data.get(key)
            if not isinstance(value, str) or not value:
                raise _Invalid(f"{key} must be a non-empty string")
        for key in data:
            if key not in Channels._TOP_LEVEL_KEYS:
                raise _Invalid(f"unknown key {key!r}")

    def _channel(self, index: int, table: dict[str, Any], seen: set[str]) -> Channel:
        from vibey.infrastructure.gh.services.channels import Channels

        name = table.get("name")
        valid = isinstance(name, str) and Channels._NAME.fullmatch(name) is not None
        prefix = f"channel {name!r}: " if valid else f"channel #{index}: "
        try:
            if not isinstance(name, str) or not valid:
                raise _Invalid("name must match [a-z0-9][a-z0-9-]*")
            if name in seen:
                raise _Invalid("declared twice")
            seen.add(name)
            return self._build(table)
        except _Invalid as exc:
            raise _Invalid(f"{prefix}{exc}") from exc

    def _build(self, table: dict[str, Any]) -> Channel:
        from vibey.infrastructure.gh.services.channels import Channels

        ecosystem = table.get("ecosystem")
        if not isinstance(ecosystem, str) or not Channels._NAME.fullmatch(ecosystem):
            raise _Invalid("ecosystem must match [a-z0-9][a-z0-9-]*")
        publisher = table.get("publisher")
        if publisher not in Channels.PUBLISHERS:
            raise _Invalid(f"publisher must be one of {', '.join(Channels.PUBLISHERS)}")
        branches = self._strings(table, "branches")
        definition = self._strings(table, "definition")
        excludes = table.get("excludes")
        if not isinstance(excludes, str) or not excludes:
            raise _Invalid("excludes must say what the install does not include (sub-doctrine 2.b)")
        enabled = table.get("enabled")
        if not isinstance(enabled, bool):
            raise _Invalid("enabled must be true or false")
        credential = table.get("credential", "")
        if not isinstance(credential, str) or (
            credential and not Channels._CREDENTIAL.fullmatch(credential)
        ):
            raise _Invalid(
                "credential must be a secret NAME such as AUR_SSH_PRIVATE_KEY, never a value"
            )
        extra: dict[str, Any] = {"credential": credential}
        grace = table.get("grace_hours", 24)
        if type(grace) is not int or grace < 0:
            raise _Invalid("grace_hours must be a whole number of hours, 0 or more")
        extra["grace_hours"] = grace
        if "runner" in table:
            runner = table["runner"]
            if not isinstance(runner, str) or not runner:
                raise _Invalid("runner must be a non-empty string")
            extra["runner"] = runner
        probe, probe_reason = self._probe(table)
        extra["probe"] = probe
        extra["probe_reason"] = probe_reason
        extra["files"] = self._pairs(table, "files", non_empty=True)
        extra["options"] = self._pairs(table, "options", non_empty=False)
        for key in Channels._TEXT_KEYS:
            if key in table:
                if not isinstance(table[key], str):
                    raise _Invalid(f"{key} must be a string")
                extra[key] = table[key]
        extra["assets"] = self._list(table, "assets", "assets must be a list of strings")
        extra["commands"] = self._commands(table)
        allowed = {f.name for f in fields(Channel)} | {"probe_reason"}
        for key in table:
            if key not in allowed:
                raise _Invalid(f"unknown key {key!r}")
        channel = Channel(
            name=table["name"],
            ecosystem=ecosystem,
            publisher=publisher,
            branches=branches,
            definition=definition,
            excludes=excludes,
            enabled=enabled,
            **extra,
        )
        self._require(channel)
        return channel

    @staticmethod
    def _strings(table: dict[str, Any], key: str) -> tuple[str, ...]:
        value = table.get(key)
        if not isinstance(value, list) or not value:
            raise _Invalid(f"{key} must be a non-empty list of strings")
        if not all(isinstance(v, str) and v for v in value):
            raise _Invalid(f"{key} must be a non-empty list of strings")
        return tuple(value)

    @staticmethod
    def _list(table: dict[str, Any], key: str, message: str) -> tuple[str, ...]:
        value = table.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
            raise _Invalid(message)
        return tuple(value)

    @staticmethod
    def _commands(table: dict[str, Any]) -> tuple[tuple[str, ...], ...]:
        value = table.get("commands", [])
        message = "commands must be a list of lists of strings"
        if not isinstance(value, list):
            raise _Invalid(message)
        for command in value:
            if not isinstance(command, list) or not all(isinstance(v, str) and v for v in command):
                raise _Invalid(message)
        return tuple(tuple(command) for command in value)

    @staticmethod
    def _pairs(table: dict[str, Any], key: str, *, non_empty: bool) -> tuple[tuple[str, str], ...]:
        value = table.get(key, {})
        if not isinstance(value, dict):
            raise _Invalid(f"{key} must be a table of strings")
        for left, right in value.items():
            if not isinstance(right, str) or (non_empty and not (left and right)):
                raise _Invalid(f"{key} must be a table of strings")
        return tuple(sorted(value.items()))

    @staticmethod
    def _probe(table: dict[str, Any]) -> tuple[Probe | None, str]:
        from vibey.infrastructure.gh.services.channels import Channels

        reason = table.get("probe_reason", "")
        has_reason = isinstance(reason, str) and bool(reason)
        if "probe" not in table:
            if not has_reason:
                raise _Invalid(
                    "declare a probe, or a probe_reason saying why its version cannot be read"
                )
            return None, reason
        raw = table["probe"]
        if not isinstance(raw, dict):
            raise _Invalid("probe must be a table")
        if has_reason:
            raise _Invalid("declare a probe or a probe_reason, not both")
        for key in raw:
            if key not in Channels._PROBE_KEYS:
                raise _Invalid(f"unknown probe key {key!r}")
        url = raw.get("url")
        if not isinstance(url, str) or not url.startswith("https://"):
            raise _Invalid("probe.url must be an https:// URL")
        extras = {k: raw.get(k, "") for k in ("json", "pattern")}
        if any(not isinstance(v, str) for v in extras.values()):
            raise _Invalid("probe.json and probe.pattern must be strings")
        accept = raw.get("accept", "*/*")
        if not isinstance(accept, str):
            raise _Invalid("probe.accept must be a string")
        if "{version}" not in url and not (extras["json"] or extras["pattern"]):
            raise _Invalid("a probe URL without {version} must read a value with json or pattern")
        if extras["pattern"]:
            try:
                groups = re.compile(extras["pattern"]).groups
            except re.error:
                groups = -1
            if groups != 1:
                raise _Invalid("probe.pattern must compile with exactly one group")
        return Probe(url=url, accept=accept, **extras), ""

    @staticmethod
    def _require(channel: Channel) -> None:
        from vibey.infrastructure.gh.services.channels import Channels

        for key in Channels._REQUIRED_BY_PUBLISHER.get(channel.publisher, ()):
            value = getattr(channel, key)
            missing = not value
            if key == "upstream":
                missing = not Channels._REPOSITORY.fullmatch(value)
            if key == "commands":
                missing = missing or any(not command for command in value)
            if missing:
                raise _Invalid(f"publisher {channel.publisher} needs {key}")
