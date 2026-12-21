# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass

from vibey.infrastructure.gh.models.changelog_file_config import ChangelogFileConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


@dataclass(frozen=True)
class ChangelogConfig:
    """`[changelog]`: one fragment file per change, folded into the changelog at release.

    Every pull request used to edit the same `## [Unreleased]` lines, so concurrent pull
    requests conflicted on every merge -- and a `merge=union` attribute does not help on
    GitHub, whose mergeability never runs a custom merge driver, and can silently duplicate
    a heading where it does run. A fragment is a new file whose name no other change takes,
    so it cannot conflict. `vibey-gh changelog assemble` folds the fragments in and deletes
    them; `vibey-gh promote` does that, and cuts the version's section, in the release
    commit. `vibey-gh changelog check` refuses a pull request that changes a `require_for`
    path without adding a fragment (unless it carries `skip_label`), that adds a malformed
    one, or that edits an unreleased section by hand.

    Off by default, so an adopter's pull requests and releases are unchanged until it
    declares the table.
    """

    enabled: bool = False
    files: tuple[ChangelogFileConfig, ...] = (ChangelogFileConfig("CHANGELOG.md"),)
    types: tuple[tuple[str, str], ...] = InfrastructureGhConfig.DEFAULT_CHANGELOG_TYPES
    require_for: tuple[str, ...] = ()
    skip_label: str = "no-changelog"
    release_heading: str = "[{version}] ({date})"

    def __post_init__(self) -> None:
        if not isinstance(self.enabled, bool):
            raise ValueError("changelog.enabled must be a boolean")  # noqa: TRY004
        if self.enabled and not self.files:
            raise ValueError("changelog.files must name at least one changelog when enabled")
        for key, values in (
            ("changelog.files.changelog", [entry.changelog for entry in self.files]),
            ("changelog.files.fragments", [entry.fragments for entry in self.files]),
        ):
            if len(set(values)) != len(values):
                raise ValueError(f"{key} entries must be unique")
        if not self.types:
            raise ValueError("changelog.types must declare at least one type")
        for kind, title in self.types:
            if not InfrastructureGhConfig._CHANGELOG_TYPE.fullmatch(kind):
                raise ValueError(
                    f"changelog.types keys must be lowercase words joined by hyphens: {kind!r}"
                )
            if not isinstance(title, str) or not title.strip() or "\n" in title:
                raise ValueError(f"changelog.types.{kind} must be a one-line heading")
        titles = [title.strip().lower() for _, title in self.types]
        if len(set(titles)) != len(titles):
            raise ValueError("changelog.types headings must be unique")
        InfrastructureGhConfig._unique_nonempty("changelog.require_for", self.require_for)
        for pattern in self.require_for:
            if pattern.startswith("/"):
                raise ValueError(
                    "changelog.require_for entries are repository-root relative,"
                    f" without a leading '/': {pattern!r}"
                )
        if not isinstance(self.skip_label, str) or "\n" in self.skip_label:
            raise ValueError("changelog.skip_label must be a one-line label name")
        if not isinstance(self.release_heading, str) or "\n" in self.release_heading:
            raise ValueError("changelog.release_heading must be a single line")
        names = set(InfrastructureGhConfig._RELEASE_PLACEHOLDER.findall(self.release_heading))
        if "version" not in names or not names <= {"version", "date"}:
            raise ValueError(
                "changelog.release_heading must contain {version} and no placeholder but"
                f" {{version}} and {{date}}: {self.release_heading!r}"
            )

    @property
    def titles(self) -> dict[str, str]:
        """Each type's heading, in the configured order."""
        return dict(self.types)

    @classmethod
    def from_table(cls, table: Mapping[str, object]) -> ChangelogConfig:
        """`[changelog]` as written, every absent key falling back to the default.

        `types` is a table whose order is the headings' order; `files` an array of tables.
        """
        known = {f.name for f in dataclasses.fields(cls)}
        unknown = sorted(set(table) - known)
        if unknown:
            raise ValueError(f"changelog: unknown key(s) {', '.join(unknown)}")
        values: dict[str, object] = {
            key: table[key] for key in ("enabled", "skip_label", "release_heading") if key in table
        }
        if "require_for" in table:
            patterns = table["require_for"]
            if not isinstance(patterns, list) or not all(isinstance(p, str) for p in patterns):
                raise ValueError("changelog.require_for must be a list of strings")
            values["require_for"] = tuple(patterns)
        if "types" in table:
            types = table["types"]
            if not isinstance(types, Mapping):
                raise ValueError("changelog.types must be a table of type = heading")
            values["types"] = tuple((str(kind), title) for kind, title in types.items())
        if "files" in table:
            files = table["files"]
            if not isinstance(files, list) or not all(isinstance(f, Mapping) for f in files):
                raise ValueError("changelog.files must be an array of tables")
            entry_keys = {f.name for f in dataclasses.fields(ChangelogFileConfig)}
            parsed = []
            for entry in files:
                extra = sorted(set(entry) - entry_keys)
                if extra:
                    raise ValueError(f"changelog.files: unknown key(s) {', '.join(extra)}")
                if "changelog" not in entry:
                    raise ValueError("changelog.files entries must name a changelog")
                parsed.append(ChangelogFileConfig(**dict(entry)))
            values["files"] = tuple(parsed)
        return cls(**values)  # type: ignore[arg-type]
