# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What one run is given, as a JSON document the conductor writes into the run's own folder and
a runner reads back (SP-LOOPS Phase 4, Task 2; R1, R6, R13).

The runners never import `vibey`, so a run's snapshot reaches one as this document, named by
`--capabilities PATH`. It carries the snapshot's digest, the run's plugin copies, the skills the
catalog enables by qualified name (`plugin:skill`, in catalog order: a skill the index skipped is
never named, R6), the MCP servers, the person's `builtin_web`, `instruction_files`,
`instruction_max_bytes`, `capability_prompt_tokens` and `capability_answer_tokens`, and the run's
input folders. Version 2 added the two token budgets (SP-LOOPS Phase 5, R8); a version-1 document
is refused by its version, before a missing key is looked for, so the refusal says what is wrong.

**Written canonically.** Sorted keys, ASCII only, no spaces: the same document is the same text.
An MCP server is written in the `[[loops.mcp_servers]]` table shape, with `env_allow` as names
only; no environment value is ever read here, let alone written.

**Read strictly.** Every key is known and present. The servers and the five settings are parsed
back through `BundleSpec.from_mapping`, so one validator governs both files, the refusal of a
secret-named `env_allow` included. Every plugin folder must resolve (symlinks followed) to a
folder strictly inside the document's own folder that holds `.claude-plugin/plugin.json` reached
through no symlink; every input folder must be absolute; every skill must be `plugin:skill`. Any
refusal is a `SnapshotDocumentError`. Declared by
`interfaces/snapshot_document_interface.py::SnapshotDocumentInterface`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Self

from vibey.capabilities.runners.models.bundle_error import BundleError
from vibey.capabilities.runners.models.capability_snapshot import CapabilitySnapshot
from vibey.capabilities.runners.models.mcp_server_spec import McpServerSpec
from vibey.capabilities.runners.models.snapshot_document_error import SnapshotDocumentError
from vibey.capabilities.runners.services.bundle_spec import BundleSpec
from vibey.capabilities.runners.services.interfaces.bundle_spec_interface import BundleSpecInterface
from vibey.capabilities.runners.services.interfaces.snapshot_document_interface import (
    SnapshotDocumentInterface,
)
from vibey.capabilities.runners.services.path_probe import PathProbe


@dataclass(frozen=True, slots=True)
class SnapshotDocument(SnapshotDocumentInterface):
    """Declared by `interfaces/snapshot_document_interface.py::SnapshotDocumentInterface`."""

    DOCUMENT_VERSION: ClassVar = 2

    """The only document version this code writes and reads: 2 since the token budgets (Phase 5)."""

    DIGEST_PATTERN: ClassVar = re.compile(r"sha256:[0-9a-f]{64}")

    """A snapshot digest (match with `fullmatch`)."""

    SKILL_PATTERN: ClassVar = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*:[A-Za-z0-9][A-Za-z0-9._-]*")

    """A qualified skill name, `plugin:skill` (match with `fullmatch`)."""

    PLUGIN_MARKER: ClassVar = (".claude-plugin", "plugin.json")

    """What every plugin folder in a document holds."""

    _KEYS: ClassVar = frozenset(
        {
            "version",
            "digest",
            "plugin_dirs",
            "skills",
            "mcp_servers",
            "builtin_web",
            "instruction_files",
            "instruction_max_bytes",
            "capability_prompt_tokens",
            "capability_answer_tokens",
            "folders",
        }
    )

    _SETTINGS: ClassVar = (
        "mcp_servers",
        "builtin_web",
        "instruction_files",
        "instruction_max_bytes",
        "capability_prompt_tokens",
        "capability_answer_tokens",
    )

    """The keys `BundleSpec.from_mapping` reads back: the one `[loops]` rule governs them here too."""

    _WHERE: ClassVar = "the capability document"

    _PROBE: ClassVar = PathProbe()

    """Resolves and asks what is at a path the same way on every Python."""

    version: int
    digest: str
    plugin_dirs: tuple[Path, ...]
    skills: tuple[str, ...]
    mcp_servers: tuple[McpServerSpec, ...]
    builtin_web: bool
    instruction_files: tuple[str, ...]
    instruction_max_bytes: int
    capability_prompt_tokens: int
    capability_answer_tokens: int
    folders: tuple[Path, ...]

    @classmethod
    def of(
        cls, snapshot: CapabilitySnapshot, bundle: BundleSpecInterface, folders: Sequence[Path]
    ) -> Self:
        """The document for `snapshot`. An input folder that is not absolute is refused here,
        by the reader's own rule and error, so a document a runner would refuse is never
        written."""
        return cls(
            version=SnapshotDocument.DOCUMENT_VERSION,
            digest=snapshot.digest,
            plugin_dirs=snapshot.plugin_dirs,
            skills=tuple(f"{entry.plugin}:{entry.name}" for entry in snapshot.skills.skills),
            mcp_servers=snapshot.mcp_servers,
            builtin_web=bundle.builtin_web,
            instruction_files=bundle.instruction_files,
            instruction_max_bytes=bundle.instruction_max_bytes,
            capability_prompt_tokens=bundle.capability_prompt_tokens,
            capability_answer_tokens=bundle.capability_answer_tokens,
            folders=tuple(
                cls._folder(str(folder), f"folders[{index}]")
                for index, folder in enumerate(folders)
            ),
        )

    def to_json(self) -> str:
        document = {
            "version": self.version,
            "digest": self.digest,
            "plugin_dirs": [str(path) for path in self.plugin_dirs],
            "skills": list(self.skills),
            "mcp_servers": [self._table(server) for server in self.mcp_servers],
            "builtin_web": self.builtin_web,
            "instruction_files": list(self.instruction_files),
            "instruction_max_bytes": self.instruction_max_bytes,
            "capability_prompt_tokens": self.capability_prompt_tokens,
            "capability_answer_tokens": self.capability_answer_tokens,
            "folders": [str(path) for path in self.folders],
        }
        return json.dumps(document, sort_keys=True, ensure_ascii=True, separators=(",", ":"))

    @staticmethod
    def _table(server: McpServerSpec) -> dict[str, object]:
        """`server` as a `[[loops.mcp_servers]]` table: names, never values."""
        table: dict[str, object] = {
            "name": server.name,
            "trust": server.trust,
            "env_allow": list(server.env_allow),
        }
        if server.command is not None:
            table["command"] = list(server.command)
        if server.url is not None:
            table["url"] = server.url
        return table

    # -- the strict reading -----------------------------------------------------------------------

    @classmethod
    def from_json(cls, text: str, folder: Path) -> Self:
        raw = cls._object(text)
        digest = raw["digest"]
        if not isinstance(digest, str) or SnapshotDocument.DIGEST_PATTERN.fullmatch(digest) is None:
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: digest must be sha256: and 64 lowercase hexadecimal digits"
            )
        try:
            bundle = BundleSpec.from_mapping(
                {"plugins": [], **{k: raw[k] for k in SnapshotDocument._SETTINGS}}
            )
        except BundleError as exc:
            raise SnapshotDocumentError(f"{SnapshotDocument._WHERE}: {exc}") from exc
        base = SnapshotDocument._PROBE.real(folder)
        return cls(
            version=SnapshotDocument.DOCUMENT_VERSION,
            digest=digest,
            plugin_dirs=tuple(
                cls._plugin_dir(entry, f"plugin_dirs[{index}]", base)
                for index, entry in enumerate(cls._list(raw, "plugin_dirs"))
            ),
            skills=tuple(
                cls._skill(entry, f"skills[{index}]")
                for index, entry in enumerate(cls._list(raw, "skills"))
            ),
            mcp_servers=bundle.mcp_servers,
            builtin_web=bundle.builtin_web,
            instruction_files=bundle.instruction_files,
            instruction_max_bytes=bundle.instruction_max_bytes,
            capability_prompt_tokens=bundle.capability_prompt_tokens,
            capability_answer_tokens=bundle.capability_answer_tokens,
            folders=tuple(
                cls._folder(entry, f"folders[{index}]")
                for index, entry in enumerate(cls._list(raw, "folders"))
            ),
        )

    @staticmethod
    def _object(text: str) -> Mapping[str, object]:
        """The document's top-level object, with every key known, the version this code writes,
        and no key missing. The version is checked before the missing keys, so a document of
        another version is refused for its version, not for a key that version never had."""
        try:
            raw = json.loads(text)
        except (ValueError, RecursionError) as exc:  # RecursionError: nesting deeper than Python
            raise SnapshotDocumentError(f"{SnapshotDocument._WHERE} is not JSON: {exc}") from exc
        if not isinstance(raw, dict):
            raise SnapshotDocumentError(f"{SnapshotDocument._WHERE} must be a JSON object")
        unknown = sorted(set(raw) - SnapshotDocument._KEYS)
        if unknown:
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: {ascii(unknown[0])} is not a known key"
            )
        version = raw.get(
            "version", SnapshotDocument.DOCUMENT_VERSION
        )  # absent: named below, as missing
        if isinstance(version, bool) or version != SnapshotDocument.DOCUMENT_VERSION:
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: version {ascii(version)} is not one this runner knows "
                f"(it knows {SnapshotDocument.DOCUMENT_VERSION})"
            )
        missing = sorted(SnapshotDocument._KEYS - set(raw))
        if missing:
            raise SnapshotDocumentError(f"{SnapshotDocument._WHERE}: {missing[0]} is missing")
        return raw

    @staticmethod
    def _list(raw: Mapping[str, object], key: str) -> list[object]:
        value = raw[key]
        if not isinstance(value, list):
            raise SnapshotDocumentError(f"{SnapshotDocument._WHERE}: {key} must be a list")
        return value

    @staticmethod
    def _plugin_dir(entry: object, where: str, base: Path) -> Path:
        """`entry` resolved, when it is a plugin folder strictly inside `base` whose
        `.claude-plugin/plugin.json` is a regular file reached through no symlink."""
        if not isinstance(entry, str) or not Path(entry).is_absolute() or ".." in Path(entry).parts:
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: {where} must be an absolute path with no '..'"
            )
        try:
            real = SnapshotDocument._PROBE.real(Path(entry))
            inside = real != base and real.is_relative_to(base)
            marker = real.joinpath(*SnapshotDocument.PLUGIN_MARKER)
            held = (
                inside
                and SnapshotDocument._PROBE.real(marker) == marker
                and SnapshotDocument._PROBE.is_file(marker)
            )
        except (OSError, ValueError) as exc:  # e.g. a folder that cannot be searched, a NUL
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: {where} cannot be checked: {exc}"
            ) from exc
        if not inside:
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: {where} {ascii(entry)} is outside the document's folder {base}"
            )
        if not held:
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: {where} {ascii(entry)} is not a plugin folder holding "
                f"{'/'.join(SnapshotDocument.PLUGIN_MARKER)}"
            )
        return real

    @staticmethod
    def _skill(entry: object, where: str) -> str:
        if not isinstance(entry, str) or SnapshotDocument.SKILL_PATTERN.fullmatch(entry) is None:
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: {where} must be written plugin:skill"
            )
        return entry

    @staticmethod
    def _folder(entry: object, where: str) -> Path:
        if not isinstance(entry, str) or "\x00" in entry or not Path(entry).is_absolute():
            raise SnapshotDocumentError(
                f"{SnapshotDocument._WHERE}: {where} must be an absolute path"
            )
        return Path(entry)
