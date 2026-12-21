# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re

from vibey.infrastructure.gh.models.announce_records import AnnounceRecords
from vibey.infrastructure.gh.services.interfaces.announce_interface import AnnounceInterface


class Announce(AnnounceInterface):
    """`vibey-gh announce`: what a docs deploy tells the community, in a few lines.

    A published channel says what changed, concisely: one line per merged change, grouped
    Breaking / Added / Fixed / Other, capped, with the rest counted and linked, and the
    published surfaces after it. Configured by `[announce]` (`vibey.infrastructure.gh.models.announce_config.AnnounceConfig`).

    Three rules it holds and does not let configuration loosen:

    - **The range is a position, never a time (sub-doctrine 10.g).** The integration channel
      announces the commits since the release commit the previous accepted announcement
      covered. That commit is read back from the Actions API: every run of the release-surfaces
      workflow is titled `<name> · <branch> · <release commit or release run id>`
      (`RUN_TITLE`), and only a run whose `ANNOUNCED_STEP` succeeded counts: the step runs
      only when the webhook accepted the post AND the position was not `unknown`. A history
      that could not be READ makes the announcement `unknown`, which is never recorded, so the
      next one covers the span again; a history that was read and holds no usable position
      (the first announcement, a force-push, an exhausted window) re-anchors, is recorded, and
      says so. A commit already announced for its branch is not posted again. A release
      announces its own notes, the version's section of the changelog, with the tag range when
      one resolves.
    - **Commit subjects are data.** Every one passes through `ChangelogComposer.escape`, and the
      payload carries `allowed_mentions: {"parse": []}`, so a subject cannot ping anyone, open a
      link, or format the message.
    - **A deploy is never failed by its announcement (12.e).** No webhook: said and passed. A
      webhook that fails: a `::warning::`. The URL is never printed.

    Why not `?branch=` on the runs endpoint, the obvious query: a `workflow_run` run is
    attributed to the repository's DEFAULT branch whatever branch released, so filtering by
    branch finds nothing for the release branch, and a run's own `head_sha` is the default
    branch's head when the run started, which can be a commit newer than the one it published.
    Taking either as the position would skip commits. The run title carries the branch and the
    commit the run actually published.
    """

    ANNOUNCED_STEP = "Record the announced position"

    RUN_TITLE = re.compile(r" · (?P<branch>[^\s·]+) · (?P<ref>[0-9a-f]{40}|\d+)$")

    WEBHOOK_ENV = "DISCORD_WEBHOOK_URL"

    _SUPPRESS_EMBEDS = 1 << 2

    _SHA = AnnounceRecords.HEX_SHA

    API_RUN_WINDOW = 1000

    _SUBJECT = re.compile(
        r"^(?P<type>[a-z][a-z0-9-]*)(?:\((?P<scope>[^)]*)\))?(?P<bang>!)?: (?P<description>.+)$"
    )

    _TRAILING_PR = re.compile(r"\s*\(#(?P<number>[0-9]+)\)\s*$", re.ASCII)

    _PR_REFERENCE = re.compile(r"(?<![\w/&])#(?P<number>[0-9]+)\b", re.ASCII)

    _BLANK = frozenset(
        [0x115F, 0x1160, 0x3164, 0xFFA0, *range(0xFE00, 0xFE10), *range(0xE0100, 0xE01F0)]
    )

    _MARKDOWN = re.compile(r"([\\*_~`|>\[\]()#<:@])")

    _HEADING_TYPES = {
        "features": "feat",
        "added": "feat",
        "bug fixes": "fix",
        "fixed": "fix",
        "fixes": "fix",
        "documentation": "docs",
        "performance improvements": "perf",
        "code refactoring": "refactor",
        "changed": "refactor",
        "tests": "test",
        "build system": "build",
        "continuous integration": "ci",
        "miscellaneous chores": "chore",
        "reverts": "revert",
    }

    _BREAKING_HEADINGS = {"breaking changes", "breaking change", "breaking"}

    _VERSION_HEADING = re.compile(r"^## \[?(?P<version>[^\]\s(]+)\]?")

    _ENTRY_SCOPE = re.compile(r"^\*\*(?P<scope>[^*]+?):\*\*\s*")

    _MARKDOWN_LINK = re.compile(r"\[(?P<text>[^\]]*)\]\([^)]*\)")

    _SENTENCE_END = re.compile(r"(?<=[\w)`'\"])[.;](?=\s+[A-Z`(*\[]|\s*$)")

    _SURFACES = (
        ("paper.pdf", "paper PDF"),
        ("paper.docx", "paper DOCX"),
        ("paper/index.html", "paper HTML"),
        ("book.pdf", "book PDF"),
        ("book.epub", "book EPUB"),
        ("book-print.html", "book print"),
    )

    @staticmethod
    def _units(text: str) -> int:
        """`text`'s length as Discord counts it: UTF-16 code units, so an emoji costs two.

        Module-level because it is arithmetic on a string that every class here needs, with no
        state to hold; a class around it would be a namespace, not an object.
        """
        return len(text.encode("utf-16-le")) // 2

    @staticmethod
    def _plural(count: int, noun: str) -> str:
        """`1 change`, `2 changes`. Module-level for the reason `_units` is."""
        return f"{count} {noun}" if count == 1 else f"{count} {noun}s"
