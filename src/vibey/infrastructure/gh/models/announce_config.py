# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

type TomlTable = dict[str, Any]  # Any: what tomllib.loads returns; each reader checks its values


@dataclass(frozen=True)
class AnnounceConfig:
    """`[announce]`: the changelog `vibey-gh announce` posts after a docs deploy (12.e).

    The webhook is a repository secret named by `webhook_secret`, never a value in this
    file. Every key has a default that is a working announcement, so an adopter writes only
    what differs (ADR-0018):

    - `max_changes` (8): lines listed before `…and N more`. A breaking change is never
      counted against it and never dropped: it is listed first, and only when breaking
      changes alone overflow the message are the rest counted, by name, as breaking.
    - `max_subject_chars` (100): a longer description is cut with an ellipsis.
    - `max_message_chars` (2000): Discord's content limit, and the ceiling of this key.
    - `include_other` (true): whether types in no named group are listed under
      `other_group` or only counted.
    - `groups`: `[announce.groups]` maps a group's label to its types, in display order.
    - `type_words`: `[announce.type_words]` overrides the word a type prefix becomes.
    - `noise_patterns`: regular expressions over the subject; a match is hidden and counted.
    - `link_pull_requests`, `link_compare`, `link_surfaces`: which links the message carries.
    - `suppress_embeds` (true): post with Discord's no-link-preview flag.
    - `changelog_path` (CHANGELOG.md): a release announces this file's section for its
      version, the release's own notes.
    - `max_history_pages` (10): how many pages of 100 runs, and of 100 compared commits,
      are read looking for the previous announcement and the commits since it; 10 is also
      the most, because the Actions API serves a status-filtered run listing only to its
      1000th result. Commits beyond are counted; a history with no accepted announcement
      inside the window re-anchors, and says so (10.g).
    - `max_history_candidates` (20): how many runs for the branch whose announcement was
      NOT accepted are read (one jobs call each) before the history is called structural
      and the announcement re-anchors, saying so, rather than paging on or staying unknown
      on every run from then on.
    """

    enabled: bool = True
    webhook_secret: str = "DISCORD_WEBHOOK_URL"
    username: str = "vibey"
    max_changes: int = 8
    max_subject_chars: int = 100
    max_message_chars: int = InfrastructureGhConfig.DISCORD_CONTENT_LIMIT
    include_other: bool = True
    breaking_group: str = "Breaking"
    other_group: str = "Other"
    groups: tuple[tuple[str, tuple[str, ...]], ...] = InfrastructureGhConfig.DEFAULT_ANNOUNCE_GROUPS
    type_words: tuple[tuple[str, str], ...] = InfrastructureGhConfig.DEFAULT_ANNOUNCE_TYPE_WORDS
    noise_patterns: tuple[str, ...] = InfrastructureGhConfig.DEFAULT_ANNOUNCE_NOISE
    link_pull_requests: bool = True
    link_compare: bool = True
    link_surfaces: bool = True
    suppress_embeds: bool = True
    changelog_path: str = "CHANGELOG.md"
    max_history_pages: int = 10
    max_history_candidates: int = 20

    def __post_init__(self) -> None:
        for name in (
            "enabled",
            "include_other",
            "link_pull_requests",
            "link_compare",
            "link_surfaces",
            "suppress_embeds",
        ):
            if not isinstance(getattr(self, name), bool):
                raise TypeError(f"announce.{name} must be true or false")
        if (
            not isinstance(self.webhook_secret, str)
            or not InfrastructureGhConfig.SECRET_NAME_PATTERN.fullmatch(self.webhook_secret)
            # GitHub reserves the prefix: no repository secret can be named GITHUB_*.
            or self.webhook_secret.upper().startswith("GITHUB_")
        ):
            raise ValueError(
                f"announce.webhook_secret is not a valid secret name: {self.webhook_secret!r}"
            )
        if not isinstance(self.username, str) or not self.username.strip():
            raise ValueError("announce.username must be 1 to 80 characters")
        if len(self.username) > 80:
            raise ValueError("announce.username must be 1 to 80 characters")
        lowered = self.username.lower()
        if lowered.strip() in ("everyone", "here") or any(
            word in lowered for word in InfrastructureGhConfig._DISCORD_USERNAME_FORBIDDEN
        ):
            raise ValueError(
                f"announce.username {self.username!r} is one Discord refuses: no"
                f" {', '.join(InfrastructureGhConfig._DISCORD_USERNAME_FORBIDDEN)}, 'everyone' or 'here'"
            )
        for name, low, high in (
            ("max_changes", 1, 50),
            ("max_subject_chars", 20, 400),
            ("max_message_chars", 200, InfrastructureGhConfig.DISCORD_CONTENT_LIMIT),
            ("max_history_pages", 1, 10),
            ("max_history_candidates", 1, 100),
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValueError(f"announce.{name} must be an integer from {low} to {high}")
        labels = [self.breaking_group, self.other_group, *(label for label, _ in self.groups)]
        if not all(isinstance(label, str) for label in labels):
            raise TypeError("announce group labels, breaking_group and other_group are text")
        if any(not label.strip() for label in labels) or len(set(labels)) != len(labels):
            raise ValueError(
                "announce group labels, breaking_group and other_group must be non-empty"
                " and distinct"
            )
        seen: set[str] = set()
        for label, types in self.groups:
            if not types:
                raise ValueError(f"announce.groups.{label} names no type")
            for kind in types:
                if not InfrastructureGhConfig._ANNOUNCE_TYPE.fullmatch(kind):
                    raise ValueError(f"announce.groups.{label}: {kind!r} is not a commit type")
                if kind in seen:
                    raise ValueError(f"announce.groups: {kind!r} is in more than one group")
                seen.add(kind)
        for kind, word in self.type_words:
            if not InfrastructureGhConfig._ANNOUNCE_TYPE.fullmatch(kind) or not word.strip():
                raise ValueError(f"announce.type_words: {kind!r} = {word!r} is not usable")
        for pattern in self.noise_patterns:
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"announce.noise_patterns: {pattern!r}: {exc}") from exc
        path = PurePosixPath(self.changelog_path)
        # It is also written, raw, into a link the message carries: nothing that could close
        # the link's `(<…>)` or start another is allowed in it.
        if (
            not InfrastructureGhConfig._CHANGELOG_PATH.fullmatch(self.changelog_path)
            or path.is_absolute()
            or ".." in path.parts
        ):
            raise ValueError(
                "announce.changelog_path must be a repository-relative path of letters,"
                " digits and . _ / -"
            )

    @classmethod
    def from_table(cls, section: TomlTable) -> AnnounceConfig:
        """`[announce]` as TOML hands it over, with its structured keys frozen in order."""
        groups = section.get("groups", {label: list(types) for label, types in cls.groups})
        words = section.get("type_words", {})
        noise = section.get("noise_patterns", list(cls.noise_patterns))
        if not isinstance(groups, dict) or not all(isinstance(v, list) for v in groups.values()):
            raise ValueError('announce.groups must be a table of label = ["type", ...]')
        if not isinstance(words, dict) or not all(isinstance(v, str) for v in words.values()):
            raise ValueError('announce.type_words must be a table of type = "Word"')
        if not isinstance(noise, list) or not all(isinstance(v, str) for v in noise):
            raise ValueError("announce.noise_patterns must be a list of strings")
        # An override replaces one word and keeps the rest, so naming `docs = "Guide"` does
        # not silently turn every other type back into its bare prefix.
        merged = dict(cls.type_words) | words
        scalars = {
            name: section[name]
            for name in InfrastructureGhConfig._ANNOUNCE_SCALARS
            if name in section
        }
        return cls(
            **scalars,
            groups=tuple((str(label), tuple(types)) for label, types in groups.items()),
            type_words=tuple(merged.items()),
            noise_patterns=tuple(noise),
        )
