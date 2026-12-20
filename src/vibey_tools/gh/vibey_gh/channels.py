# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A declared release-channel registry and the renderer for each channel's templates.

Sub-doctrine 2.b: every packaging definition lives in the repository as code, and every
channel is a support surface published by the same automation as everything else. This is
the conductor's data layer (ADR-0019): one generic registry format and one renderer. Nothing
here names a project, AUR or Homebrew (12.c). Stdlib only; `tomllib` is stdlib.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Final

SCHEMA: Final = 1
PUBLISHERS: Final = (
    "workflow",
    "in-tree",
    "release-asset",
    "git-push",
    "pull-request",
    "command",
)

_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_CREDENTIAL = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
_REPOSITORY = re.compile(r"^[\w.-]+/[\w.-]+$")
_TOKEN = re.compile(r"@([A-Z][A-Z0-9_]*)(?::([^@\s]+))?@")

_TOP_LEVEL_KEYS: Final = frozenset(
    {
        "schema",
        "repository",
        "governance_url",
        "governance_path",
        "release_tag",
        "release_url",
        "committer_name",
        "committer_email",
        "channel",
    }
)
_PROBE_KEYS: Final = frozenset({"url", "json", "pattern", "accept"})
_TEXT_KEYS: Final = (
    "workflow",
    "job",
    "remote",
    "push_branch",
    "commit_message",
    "upstream",
    "base",
    "branch_name",
    "pr_title",
    "pr_body",
)
_REQUIRED_BY_PUBLISHER: Final = {
    "workflow": ("workflow", "job"),
    "git-push": ("remote", "files"),
    "pull-request": ("upstream", "base", "pr_title", "pr_body", "files"),
    "release-asset": ("assets",),
    "command": ("commands",),
}


class ChannelError(RuntimeError):
    pass


@dataclass(frozen=True)
class Probe:
    url: str
    json: str = ""
    pattern: str = ""
    accept: str = "*/*"


@dataclass(frozen=True)
class Channel:
    name: str
    ecosystem: str
    publisher: str
    branches: tuple[str, ...]
    definition: tuple[str, ...]
    excludes: str
    enabled: bool
    credential: str = ""
    grace_hours: int = 24
    runner: str = "ubuntu-latest"
    probe: Probe | None = None
    probe_reason: str = ""
    files: tuple[tuple[str, str], ...] = ()
    workflow: str = ""
    job: str = ""
    remote: str = ""
    push_branch: str = "main"
    commit_message: str = "vibey {version}"
    upstream: str = ""
    base: str = ""
    branch_name: str = "{channel}-{version}"
    pr_title: str = ""
    pr_body: str = ""
    assets: tuple[str, ...] = ()
    commands: tuple[tuple[str, ...], ...] = ()
    options: tuple[tuple[str, str], ...] = ()

    def option(self, key: str, default: str = "") -> str:
        return dict(self.options).get(key, default)


@dataclass(frozen=True)
class ChannelRegistry:
    source: Path
    repository: str
    governance_url: str
    governance_path: str
    release_tag: str
    release_url: str
    committer_name: str
    committer_email: str
    channels: tuple[Channel, ...]

    def enabled_for(self, branch: str) -> tuple[Channel, ...]:
        return tuple(c for c in self.channels if c.enabled and branch in c.branches)

    def named(self, name: str) -> Channel:
        for channel in self.channels:
            if channel.name == name:
                return channel
        raise ChannelError(f"no channel named {name!r} in {self.source}")


class _Invalid(Exception):
    """One problem with a declaration; the loader prefixes it with the file."""


class ChannelRegistryLoader:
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
        schema = data.get("schema")
        if type(schema) is not int or schema != SCHEMA:
            raise _Invalid("schema must be 1")
        repository = data.get("repository")
        if not isinstance(repository, str) or not _REPOSITORY.fullmatch(repository):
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
            if key not in _TOP_LEVEL_KEYS:
                raise _Invalid(f"unknown key {key!r}")

    def _channel(self, index: int, table: dict[str, Any], seen: set[str]) -> Channel:
        name = table.get("name")
        valid = isinstance(name, str) and _NAME.fullmatch(name) is not None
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
        ecosystem = table.get("ecosystem")
        if not isinstance(ecosystem, str) or not _NAME.fullmatch(ecosystem):
            raise _Invalid("ecosystem must match [a-z0-9][a-z0-9-]*")
        publisher = table.get("publisher")
        if publisher not in PUBLISHERS:
            raise _Invalid(f"publisher must be one of {', '.join(PUBLISHERS)}")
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
            credential and not _CREDENTIAL.fullmatch(credential)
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
        for key in _TEXT_KEYS:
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
            if key not in _PROBE_KEYS:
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
        for key in _REQUIRED_BY_PUBLISHER.get(channel.publisher, ()):
            value = getattr(channel, key)
            missing = not value
            if key == "upstream":
                missing = not _REPOSITORY.fullmatch(value)
            if key == "commands":
                missing = missing or any(not command for command in value)
            if missing:
                raise _Invalid(f"publisher {channel.publisher} needs {key}")


class ChannelRenderer:
    def digests(self, artifacts: Path) -> dict[str, str]:
        if not artifacts.is_dir():
            return {}
        result: dict[str, str] = {}
        for file in sorted(artifacts.iterdir()):
            if file.is_file():
                digest = hashlib.sha256()
                with file.open("rb") as handle:
                    for chunk in iter(lambda: handle.read(1 << 20), b""):
                        digest.update(chunk)
                result[file.name] = digest.hexdigest()
        return result

    def render_text(
        self,
        text: str,
        *,
        registry: ChannelRegistry,
        channel: Channel,
        version: str,
        digests: Mapping[str, str],
        source: str = "<text>",
    ) -> str:
        simple = {
            "VERSION": version,
            "GOVERNANCE_URL": registry.governance_url,
            "EXCLUDES": channel.excludes,
            "RELEASE_URL": registry.release_url.replace("{version}", version),
            "RELEASE_TAG": registry.release_tag.replace("{version}", version),
        }

        def replace(match: re.Match[str]) -> str:
            token, argument = match.group(1), match.group(2)
            if token == "SHA256" and argument is not None:
                name = argument.replace("{version}", version)
                if name not in digests:
                    raise ChannelError(f"{source}: no release artifact named {name}")
                return digests[name]
            if argument is None and token in simple:
                return simple[token]
            raise ChannelError(f"{source}: unknown token @{match.group(0)[1:-1]}@")

        return _TOKEN.sub(replace, text)

    def render_channel(
        self,
        registry: ChannelRegistry,
        channel: Channel,
        *,
        version: str,
        artifacts: Path,
        root: Path,
        out: Path,
    ) -> tuple[Path, ...]:
        digests = self.digests(artifacts)
        written: list[Path] = []
        for destination, template in channel.files:
            source = root / template
            if not source.resolve().is_relative_to(root.resolve()):
                raise ChannelError(f"{template}: template escapes the root directory")
            if not source.is_file():
                raise ChannelError(f"{template}: template not found")
            target = out / destination.replace("{version}", version)
            if not target.resolve().is_relative_to(out.resolve()):
                raise ChannelError(f"{destination}: destination escapes the output directory")
            text = self.render_text(
                source.read_text(encoding="utf-8"),
                registry=registry,
                channel=channel,
                version=version,
                digests=digests,
                source=template,
            )
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
            written.append(target)
        return tuple(written)


CHANNEL_REGISTRY_LOADER: Final = ChannelRegistryLoader()
CHANNEL_RENDERER: Final = ChannelRenderer()
