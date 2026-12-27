# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import html as html_lib
from collections.abc import Callable, Sequence

from vibey.infrastructure.gh.models.book_chapter import BookChapter
from vibey.infrastructure.gh.services.interfaces.table_of_contents_interface import (
    TableOfContentsInterface,
)


class TableOfContents(TableOfContentsInterface):
    """The chapters as the nav groups them: its section headings, with what each holds.

    The contents used to be one flat column of forty-odd chapters, the nav's own grouping
    (Guides, Reference, Architecture > Decision records, the Governance canon) nowhere to
    be seen. One table now serves both the EPUB navigation document and the print
    interior's contents page, so the two cannot disagree.

    Its seam is declared beside it in `vibey_gh/interfaces/book_interface.py`, per
    ADR-0016.
    """

    def __init__(self, chapters: Sequence[BookChapter]) -> None:
        self._chapters = chapters

    @staticmethod
    def opening(previous: Sequence[str], current: Sequence[str]) -> tuple[str, ...]:
        """The section headings `current` opens that `previous` did not already have open.

        A heading repeated later in the nav, after another section intervened, opens
        again: the nav order is the book's order, and it is never regrouped.
        """
        shared = 0
        while shared < min(len(previous), len(current)) and previous[shared] == current[shared]:
            shared += 1
        return tuple(current[shared:])

    def ordered_list(self, link: Callable[[BookChapter], str]) -> str:
        """Nested <ol>s in the EPUB 3 navigation document's shape.

        A section is a `<li>` whose first child is a `<span>` heading and whose second is
        the `<ol>` it heads -- the form the EPUB specification requires of an unlinked
        heading -- and a section is only opened when a chapter follows, so no heading is
        ever left without the list it must be followed by.
        """
        e = html_lib.escape
        lines = ["<ol>"]
        open_path: tuple[str, ...] = ()
        for chapter in self._chapters:
            opened = self.opening(open_path, chapter.sections)
            still_open = len(chapter.sections) - len(opened)
            lines.extend("</ol></li>" for _ in range(len(open_path) - still_open))
            lines.extend(f"<li><span>{e(heading)}</span><ol>" for heading in opened)
            lines.append(f'<li><a href="{e(link(chapter))}">{e(chapter.title)}</a></li>')
            open_path = chapter.sections
        lines.extend("</ol></li>" for _ in open_path)
        lines.append("</ol>")
        return "\n".join(lines)
