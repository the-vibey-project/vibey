# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re

from vibey.infrastructure.gh.models.book_chapter import BookChapter
from vibey.infrastructure.gh.models.book_error import BookError
from vibey.infrastructure.gh.services.interfaces.nav_reader_interface import NavReaderInterface


class NavReader(NavReaderInterface):
    """Reads the ordered chapter list out of a site configuration's `nav:` block.

    Not a YAML parser on purpose: this package carries no dependencies, and the nav
    blocks this family writes are a constrained shape — `- Title: file.md` entries,
    nested under `- Section:` headings to any depth, in either the indented style a
    person writes or the indentless one `yaml.safe_dump` emits for the channel sites.
    Anything outside that shape is ignored rather than misread, and an empty result is an
    error the operator can act on, never an empty book.

    Its seam is declared beside it in `vibey_gh/interfaces/book_interface.py`, per
    ADR-0016.
    """

    def read(self, config_text: str) -> list[BookChapter]:
        from vibey.infrastructure.gh.services.book import Book

        chapters: list[BookChapter] = []
        in_nav = False
        # The section headings still open, innermost last, each with the column of its
        # `-`. A line closes every section it is not strictly deeper than.
        open_sections: list[tuple[int, str]] = []
        for line in config_text.splitlines():
            if re.match(r"^nav:\s*$", line):
                in_nav = True
                open_sections = []
                continue
            if not in_nav or not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line.startswith((" ", "-")):
                break  # a new top-level key ends the nav block
            match = Book._NAV_ENTRY.match(line) or Book._NAV_SECTION.match(line)
            if match is None:
                continue
            indent = len(match.group(1))
            while open_sections and open_sections[-1][0] >= indent:
                open_sections.pop()
            title = self._title(match.group(2))
            if match.re is Book._NAV_SECTION:
                open_sections.append((indent, title))
            else:
                enclosing = tuple(heading for _, heading in open_sections)
                chapters.append(BookChapter(title, match.group(3), enclosing))
        if not chapters:
            raise BookError(
                "no chapters: the site configuration has no `- Title: file.md` nav entries"
            )
        return chapters

    @classmethod
    def _title(cls, raw: str) -> str:
        """The title as plain text, wherever the book prints it.

        YAML's quotes are syntax, not title -- the ADR entries in this repository's own
        nav are double-quoted, and the book printed the quote marks. A markdown code span
        is rendered text on the site, but a book title is plain text in the running
        heads, the contents and the EPUB navigation, so its backticks were printed too
        ("0001 — Orchestrate the `*loop` runners…").
        """
        from vibey.infrastructure.gh.services.book import Book

        if raw.startswith('"'):
            text = Book._YAML_ESCAPE.sub(cls._unescape, raw[1:-1])
        elif raw.startswith("'"):
            text = raw[1:-1].replace("''", "'")
        else:
            text = raw
        return " ".join(text.replace("`", "").split())

    @staticmethod
    def _unescape(match: re.Match[str]) -> str:
        """One escape in a double-quoted YAML title, as the character it stands for.

        The hex forms carry any code point (`\\u2014` is the em dash every ADR title
        uses); `\\n`, `\\t` and `\\r` become the space a single-line title needs; any other
        escaped character stands for itself, which covers `\\"` and `\\\\`. A code point
        UTF-8 cannot encode -- a lone surrogate, or one past U+10FFFF -- becomes U+FFFD
        rather than failing the whole book when the file is written.
        """
        code = match.group(1)
        if len(code) > 1:
            codepoint = int(code[1:], 16)
            legal = codepoint <= 0x10FFFF and not 0xD800 <= codepoint <= 0xDFFF
            return chr(codepoint) if legal else "\ufffd"
        return " " if code in "ntr" else code
