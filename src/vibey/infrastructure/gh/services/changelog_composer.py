# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

from vibey.infrastructure.gh.models.announce_config import AnnounceConfig
from vibey.infrastructure.gh.models.announcement import Announcement
from vibey.infrastructure.gh.models.change import Change
from vibey.infrastructure.gh.models.change_set import ChangeSet
from vibey.infrastructure.gh.models.commit_record import CommitRecord
from vibey.infrastructure.gh.models.release_notes import ReleaseNotes
from vibey.infrastructure.gh.models.surface import Surface
from vibey.infrastructure.gh.services.announce import Announce
from vibey.infrastructure.gh.services.flattener import Flattener
from vibey.infrastructure.gh.services.interfaces.changelog_composer_interface import (
    ChangelogComposerInterface,
)
from vibey.infrastructure.gh.services.report import Report


class ChangelogComposer(ChangelogComposerInterface):
    """Implements `ChangelogComposerInterface`. Pure: no I/O, no clock, no network."""

    def __init__(self, cfg: AnnounceConfig, repository: str, server_url: str) -> None:
        self._cfg = cfg
        self._base = f"{server_url.rstrip('/')}/{repository}"
        self._groups = {kind: label for label, kinds in cfg.groups for kind in kinds}
        self._words = dict(cfg.type_words)
        self._noise = tuple(re.compile(pattern) for pattern in cfg.noise_patterns)
        labels = [cfg.breaking_group, *(label for label, _ in cfg.groups), cfg.other_group]
        self._order = {label: index for index, label in enumerate(labels)}

    @staticmethod
    def escape(text: str) -> str:
        visible = "".join(
            ChangelogComposer._visible(char) for char in unicodedata.normalize("NFC", text)
        )
        return Announce._MARKDOWN.sub(r"\\\1", " ".join(visible.split()))

    @staticmethod
    def _visible(char: str) -> str:
        """A control character as a space; a format character or a blank filler as nothing."""
        category = unicodedata.category(char)
        if category == "Cc":
            return " "
        if category == "Cf" or ord(char) in Announce._BLANK:
            return ""
        return char

    def _change(self, kind: str, scope: str, text: str, reference: str, breaking: bool) -> Change:
        group = (
            self._cfg.breaking_group if breaking else self._groups.get(kind, self._cfg.other_group)
        )
        url = ""
        if reference.startswith("#"):
            url = f"{self._base}/pull/{reference[1:]}"
        elif reference:
            url = f"{self._base}/commit/{reference}"
        return Change(
            group=group,
            word=self._words.get(kind, kind.capitalize()),
            scope=scope,
            description=text,
            reference=reference if reference.startswith("#") else reference[:7],
            url=url,
            breaking=breaking,
        )

    def _sort(self, changes: Sequence[Change]) -> tuple[Change, ...]:
        return tuple(sorted(changes, key=lambda change: self._order[change.group]))

    def from_commits(self, commits: Sequence[CommitRecord], unread: int = 0) -> ChangeSet:
        changes: list[Change] = []
        noise = 0
        # Newest first: the compare API lists a range oldest first, and a reader wants the
        # latest change at the top of its group.
        for record in reversed(commits):
            subject = record.message.partition("\n")[0].strip()
            # Asked of `Flattener`, which owns both spellings of "breaking" for this package,
            # so an announcement can never call a change minor that a version bump called major.
            breaking = Flattener._marks_breaking(subject) or bool(
                Flattener._breaking_lines(record.message)
            )
            if not breaking and any(pattern.search(subject) for pattern in self._noise):
                noise += 1
                continue
            kind, scope, text = "", "", subject
            # Conformance is `fingerprints`' to decide, as it is for every gate in this package;
            # `_SUBJECT` only takes a conforming subject apart.
            conforming = Report.conventional_subject(subject)
            match = Announce._SUBJECT.match(subject) if conforming else None
            if match is not None:
                kind, scope, text = match["type"], match["scope"] or "", match["description"]
            number = Announce._TRAILING_PR.search(text)
            reference = record.sha
            if number is not None:
                text, reference = text[: number.start()], f"#{number['number']}"
            changes.append(self._change(kind, scope, text, reference, breaking))
        return ChangeSet(self._sort(changes), noise=noise, unread=max(unread, 0))

    def from_changelog(self, text: str, version: str) -> ReleaseNotes | None:
        lines = text.splitlines()
        start = next(
            (
                index
                for index, line in enumerate(lines)
                if (heading := Announce._VERSION_HEADING.match(line))
                and heading["version"] == version
            ),
            None,
        )
        if start is None:
            return None
        previous: str | None = None
        end = len(lines)
        for index in range(start + 1, len(lines)):
            heading = Announce._VERSION_HEADING.match(lines[index])
            if heading is not None:
                end = index
                if heading["version"].lower() != "unreleased":
                    previous = heading["version"]
                break
        changes: list[Change] = []
        kind, breaking = "", False
        entry: list[str] = []
        for line in lines[start + 1 : end]:
            if entry and line.startswith("  ") and line.strip():
                entry.append(line.strip())
                continue
            if entry:
                changes.append(self._entry(" ".join(entry), kind, breaking))
                entry = []
            if line.startswith("### "):
                heading_text = line[4:].strip().lower()
                breaking = heading_text in Announce._BREAKING_HEADINGS
                # A breaking entry's group already says what it is; it keeps only its scope.
                kind = (
                    ""
                    if breaking
                    else Announce._HEADING_TYPES.get(heading_text, heading_text.split()[0])
                )
            elif line.startswith(("* ", "- ")):
                entry = [line[2:].strip()]
        if entry:
            changes.append(self._entry(" ".join(entry), kind, breaking))
        return ReleaseNotes(ChangeSet(self._sort(changes)), previous)

    def _entry(self, text: str, kind: str, breaking: bool) -> Change:
        """One changelog bullet as a change: its `**scope:**`, its first sentence, its PR."""
        scope = ""
        match = Announce._ENTRY_SCOPE.match(text)
        if match is not None:
            scope, text = match["scope"].strip(), text[match.end() :]
        number = Announce._PR_REFERENCE.search(text)
        plain = Announce._MARKDOWN_LINK.sub(lambda link: link["text"], text)
        end = Announce._SENTENCE_END.search(plain)
        sentence = Announce._TRAILING_PR.sub("", plain[: end.start()] if end is not None else plain)
        reference = f"#{number['number']}" if number is not None else ""
        return self._change(kind, scope, sentence, reference, breaking)

    def _line(self, change: Change, limit: int) -> str:
        description = " ".join(change.description.split()).rstrip(" .;:")
        if len(description) > limit:
            description = description[: limit - 1].rstrip() + "…"
        lead = " · ".join(self.escape(part) for part in (change.word, change.scope) if part)
        body = f"{lead}: {self.escape(description)}" if lead else self.escape(description)
        if not change.reference:
            return f"- {body}"
        # Built here, never read from a subject: `#` and digits, or a short hex commit id.
        label = change.reference
        if self._cfg.link_pull_requests and change.url:
            return f"- {body} ([{label}](<{change.url}>))"
        return f"- {body} ({label})"

    def render(
        self,
        header: str,
        changes: ChangeSet,
        *,
        more_url: str = "",
        more_label: str = "",
        surfaces: Sequence[Surface] = (),
    ) -> Announcement:
        cfg = self._cfg
        breaking = [change for change in changes.changes if change.breaking]
        rest = [change for change in changes.changes if not change.breaking]
        hidden = 0
        if not cfg.include_other:
            hidden = sum(change.group == cfg.other_group for change in rest)
            rest = [change for change in rest if change.group != cfg.other_group]
        listed = rest[: cfg.max_changes]
        surface_line = ""
        if cfg.link_surfaces and surfaces:
            surface_line = "Read: " + " · ".join(
                f"[{self.escape(surface.label)}](<{surface.url}>)" for surface in surfaces
            )
        link = ""
        if more_url and cfg.link_compare:
            link = f"[{self.escape(more_label or 'full list')}](<{more_url}>)"
        # Give up the least important thing first, deciding each count in one pass over
        # prefix sums rather than by re-rendering: listed changes go from the end; then
        # breaking lines get shorter; then, only when breaking changes alone cannot fit, the
        # last of them are counted, by name, as breaking; then the surface line.
        full = cfg.max_subject_chars
        levels = list(dict.fromkeys((full, max(min(full, 40), full // 2), min(full, 40))))
        listed_units = self._prefix(listed, full)
        breaking_units = {limit: self._prefix(breaking, limit) for limit in levels}
        others = len(rest) + hidden
        for surface in dict.fromkeys((surface_line, "")):
            fixed = (header, surface)
            # Every breaking change at full length, and as many listed changes as fit.
            count = self._fit(
                [
                    self._size(
                        fixed,
                        breaking_units[full][-1] + listed_units[n],
                        self._tail(changes, 0, others - n, link),
                    )
                    for n in range(len(listed) + 1)
                ]
            )
            if count is not None:
                tail = self._tail(changes, 0, others - count, link)
                return self._assemble(
                    header, breaking, listed[:count], full, surface, tail, len(surfaces)
                )
            # No listed change; every breaking change, shorter and shorter.
            for limit in levels[1:]:
                tail = self._tail(changes, 0, others, link)
                if self._size(fixed, breaking_units[limit][-1], tail) <= cfg.max_message_chars:
                    return self._assemble(header, breaking, [], limit, surface, tail, len(surfaces))
            # As many breaking changes as fit at the shortest, the rest counted as breaking.
            shortest = levels[-1]
            count = self._fit(
                [
                    self._size(
                        fixed,
                        breaking_units[shortest][n],
                        self._tail(changes, len(breaking) - n, others, link),
                    )
                    for n in range(len(breaking) + 1)
                ]
            )
            if count is not None:
                tail = self._tail(changes, len(breaking) - count, others, link)
                return self._assemble(
                    header, breaking[:count], [], shortest, surface, tail, len(surfaces)
                )
        tail = self._tail(changes, len(breaking), others, link)
        cut = self._assemble(header, [], [], full, "", tail)
        return Announcement(self._hard_cut(cut.content, cfg.max_message_chars))

    def _prefix(self, shown: Sequence[Change], limit: int) -> list[int]:
        """`units[n]`: what the first `n` changes cost, lines and group headings, each with
        the newline before it."""
        units = [0]
        group = ""
        for change in shown:
            cost = Announce._units(self._line(change, limit)) + 1
            if change.group != group:
                group = change.group
                cost += Announce._units(f"**{self.escape(group)}**") + 1
            units.append(units[-1] + cost)
        return units

    def _tail(self, changes: ChangeSet, cut_breaking: int, cut: int, link: str) -> str:
        """The line after the list: what was left out, counted, and where to read it all."""
        more = cut + changes.unread
        tail = []
        if cut_breaking:
            tail.append(f"**+{Announce._plural(cut_breaking, 'more breaking change')}**")
        if more:
            tail.append(f"…and {more} more")
        if changes.noise:
            tail.append(f"+{Announce._plural(changes.noise, 'maintenance commit')}")
        if link:
            tail.append(link)
        return " · ".join(tail)

    @staticmethod
    def _size(fixed: Sequence[str], lines: int, tail: str) -> int:
        """The rendered length, in units, without rendering it: the header and the optional
        lines, each after a newline but the first, plus the listed lines' prefix cost."""
        parts = [part for part in (*fixed, tail) if part]
        return sum(Announce._units(part) for part in parts) + len(parts) - 1 + lines

    def _fit(self, sizes: Sequence[int]) -> int | None:
        """The largest `n` whose message, `sizes[n]` units long, fits; None when none does.
        Each size is arithmetic on prefix sums, so the whole choice is linear."""
        for count in range(len(sizes) - 1, -1, -1):
            if sizes[count] <= self._cfg.max_message_chars:
                return count
        return None

    def _assemble(
        self,
        header: str,
        breaking: Sequence[Change],
        listed: Sequence[Change],
        limit: int,
        surface: str,
        tail: str,
        links: int = 0,
    ) -> Announcement:
        body = [header]
        group = ""
        for change in [*breaking, *listed]:
            if change.group != group:
                group = change.group
                body.append(f"**{self.escape(group)}**")
            body.append(self._line(change, limit))
        body.extend(part for part in (tail, surface) if part)
        return Announcement(
            "\n".join(body),
            listed=len(breaking) + len(listed),
            surfaces=links if surface else 0,
        )

    @staticmethod
    def _hard_cut(content: str, limit: int) -> str:
        """The backstop no ordinary message reaches: cut to fit, ending in an ellipsis."""
        while Announce._units(content) > limit - 1:
            content = content[:-1]
        return content + "…"
