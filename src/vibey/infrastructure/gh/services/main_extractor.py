# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import html.parser as html_parser

from vibey.infrastructure.gh.services.interfaces.chapter_sanitizer_interface import (
    ChapterSanitizerInterface,
)
from vibey.infrastructure.gh.services.interfaces.main_extractor_interface import (
    MainExtractorInterface,
)


class MainExtractor(html_parser.HTMLParser, MainExtractorInterface):
    """Capture the subtree of the first <main>, <article>, or role="main" element.

    A parser, not a regex: the content element nests arbitrarily many <div>s (the
    ProperDocs theme wraps the body in a Bootstrap column carrying role="main"), and no
    regular expression balances that. Every decision about what survives capture and how
    it is written down belongs to the sanitizer -- this class only walks the tree.

    Its seam is declared beside it in `vibey_gh/interfaces/book_interface.py`, per
    ADR-0016.
    """

    def __init__(self, sanitizer: ChapterSanitizerInterface) -> None:
        super().__init__(convert_charrefs=False)
        self._sanitizer = sanitizer
        self.out: list[str] = []
        # The OPEN ELEMENTS, innermost last -- not a depth count. HTML permits an end tag
        # to be omitted (`<ul><li>one<li>two</ul>` is valid HTML), and `HTMLParser` does
        # not synthesize the missing ones, so a counter decremented per end tag closes
        # the wrong number of elements and emits a fragment XML cannot parse. Holding the
        # names lets an end tag close whatever it actually closes. Empty = not capturing;
        # the first entry is the content element itself, which is never emitted.
        self.open: list[str] = []
        self.strip_depth = 0  # nesting inside a chrome subtree being discarded
        self.done = False

    @property
    def depth(self) -> int:
        """How deep the walk is inside the content element.

        Kept as a read-only view over `open` because it reads better at the call sites
        that only ask "are we capturing" -- and because a second writable counter beside
        the stack is exactly the pair that would drift apart.
        """
        return len(self.open)

    def _is_target(self, tag: str, attrs: list[tuple[str, str | None]]) -> bool:
        return tag in ("main", "article") or ("role", "main") in [(k, v) for k, v in attrs]

    def _close_implied_by(self, tag: str) -> None:
        """Close the open element this start tag ends, where HTML says it ends one.

        `<li>one<li>two` is two SIBLINGS in HTML -- the second start tag closes the
        first item -- but `HTMLParser` reports both start tags and leaves the closing to
        the caller. Stacking them blindly would still be well-formed XML, so the EPUB
        would open; it would just show a list nested inside its own first item. Valid
        and wrong is not the bar, so the pairs below are honoured.

        Deliberately the small set a documentation site actually emits, not HTML's whole
        optional-end-tag table: each entry is a case that has a visible consequence in a
        rendered book.
        """
        from vibey.infrastructure.gh.services.book import Book

        closed_by = Book._IMPLIED_END_TAGS.get(tag)
        if not closed_by or len(self.open) <= 1 or self.open[-1] not in closed_by:
            return
        self.out.append(self._sanitizer.end_tag(self.open.pop()))

    def _emit(self, text: str) -> None:
        if self.depth and not self.strip_depth and not self.done:
            self.out.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.done:
            return
        if self.depth == 0:
            if self._is_target(tag, attrs):
                self.open.append(tag)
            return
        if self.strip_depth:
            # Count every element, not only the chrome tags: a discarded subtree ends
            # where its own end tag arrives, whatever is nested inside it.
            if not self._sanitizer.is_void(tag):
                self.strip_depth += 1
            return
        if self._sanitizer.is_chrome(tag, attrs):
            if not self._sanitizer.is_void(tag):
                self.strip_depth = 1
            return
        self._close_implied_by(tag)
        self.out.append(self._sanitizer.start_tag(tag, attrs))
        if not self._sanitizer.is_void(tag):
            self.open.append(tag)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.done or self.depth == 0 or self.strip_depth:
            return
        if self._sanitizer.is_chrome(tag, attrs):
            return
        self.out.append(self._sanitizer.start_tag(tag, attrs, self_closing=True))

    def handle_endtag(self, tag: str) -> None:
        if self.done or self.depth == 0:
            return
        if self.strip_depth:
            if not self._sanitizer.is_void(tag):
                self.strip_depth -= 1
            return
        if self._sanitizer.is_void(tag):
            return
        if tag not in self.open:
            # A stray end tag closing nothing this walk opened. Emitting it would put a
            # mismatched tag into the fragment; dropping it costs nothing, because there
            # is no open element it could have been meant for.
            return
        # Close everything this end tag implicitly closes, innermost first. For
        # `<ul><li>one<li>two</ul>` the `</ul>` arrives with two <li>s still open, and
        # both get the end tag HTML let the author omit.
        #
        # `while True` rather than `while self.open`, because the check above already
        # proved `tag` is on the stack: the loop always leaves through one of the two
        # returns below, and a condition that can never be false would be a branch no
        # test could ever take.
        while True:
            unclosed = self.open.pop()
            if not self.open:
                # The content element itself: its end tag ends the capture and is never
                # emitted, because the chapter is its CONTENTS, not the element.
                self.done = True
                return
            self.out.append(self._sanitizer.end_tag(unclosed))
            if unclosed == tag:
                return

    def close(self) -> None:
        """Finish the walk, closing anything the document left open.

        A truncated page -- or one whose final elements simply omit their end tags --
        would otherwise leave the fragment unbalanced, which fails the XHTML parse for
        the whole package rather than for the one chapter. Closing them here is the same
        repair `handle_endtag` makes, applied at end of input.
        """
        super().close()
        while len(self.open) > 1 and not self.done:
            self.out.append(self._sanitizer.end_tag(self.open.pop()))
        self.open.clear()

    def handle_data(self, data: str) -> None:
        self._emit(self._sanitizer.text(data))

    def handle_entityref(self, name: str) -> None:
        self._emit(self._sanitizer.entity_reference(name))

    def handle_charref(self, name: str) -> None:
        self._emit(self._sanitizer.character_reference(name))
