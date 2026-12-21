# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import datetime
import re
import uuid
from collections.abc import Mapping, Sequence
from pathlib import Path

from vibey.infrastructure.gh.models.book_chapter import BookChapter
from vibey.infrastructure.gh.models.book_error import BookError
from vibey.infrastructure.gh.models.docx_interface import DocxInterface
from vibey.infrastructure.gh.services.chapter_sanitizer import ChapterSanitizer
from vibey.infrastructure.gh.services.docx_writer import DocxWriter
from vibey.infrastructure.gh.services.html_to_docx import HtmlToDocx
from vibey.infrastructure.gh.services.interfaces.book_interface import BookInterface
from vibey.infrastructure.gh.services.interfaces.chapter_sanitizer_interface import (
    ChapterSanitizerInterface,
)
from vibey.infrastructure.gh.services.interfaces.docx_writer_interface import DocxWriterInterface
from vibey.infrastructure.gh.services.interfaces.epub_package_interface import EpubPackageInterface
from vibey.infrastructure.gh.services.interfaces.main_extractor_interface import (
    MainExtractorInterface,
)
from vibey.infrastructure.gh.services.interfaces.print_interior_interface import (
    PrintInteriorInterface,
)


class Book(BookInterface):
    """Export the published documentation as a book: an EPUB 3.0 and a print-ready HTML.

    Docs trapped in a browser cannot be printed as a desk reference or published on Amazon
    KDP without a reformatting step, which is exactly the step nobody performs (#137). This
    module removes it: chapters come from the site nav — so the copy doctrine's ordering
    (beginner tier first, engineering reference second, scholarly material last) carries into
    the book untouched, grouped under the nav's own section headings — content comes from the
    already-built site's pages, and the output is KDP-shaped by construction. The EPUB is a
    valid 3.0 package with Dublin Core metadata, a landmarks navigation and an identifier that
    is the same for the same book on every build. The print HTML is a book interior (#162):
    mirrored margins with the gutter on the binding side, a folio at the foot of every body
    page, the chapter's title as its running head, numberless front matter, and justified,
    hyphenated text in the language the book declares. The standard 6in x 9in trim is only
    the default; every physical dimension is a constructor parameter (ADR-0018).

    Deliberately stdlib-only, like everything else in this package: the EPUB container is
    plain zipfile work, the nav parser reads only the constrained `nav:` block this family's
    site configurations use, and content extraction is anchored on the built page's <main>
    element. The one step that genuinely needs a browser — HTML to PDF — is left to the
    caller's workflow, which prints with the runner's own headless Chrome or Chromium; the
    package grows no dependency for it. The stylesheet is therefore written for what Chrome's
    print engine implements — `@page` :left/:right, named pages, and margin boxes carrying
    `counter(page)` — and not for the parts of CSS Paged Media it does not (`string-set`,
    `running()`, `target-counter()`, `leaders()`).
    """

    _NAV_TITLE = r"\"(?:[^\"\\]|\\.)*\"|'(?:[^']|'')*'|[^\s\"'][^:]*?"

    _NAV_ENTRY = re.compile(rf"^(\s*)-\s+({_NAV_TITLE})\s*:\s*(\S+\.md)\s*$")

    _NAV_SECTION = re.compile(rf"^(\s*)-\s+({_NAV_TITLE})\s*:\s*$")

    _YAML_ESCAPE = re.compile(r"\\(x[0-9A-Fa-f]{2}|u[0-9A-Fa-f]{4}|U[0-9A-Fa-f]{8}|.)")

    @staticmethod
    def chapters_from_nav(config_text: str) -> list[BookChapter]:
        """The ordered chapter list from a site configuration's `nav:` block.

        ADR-0016 method of last resort, and the reason: this is the module's published façade
        -- `build_book` and the tests call it by this name, and it predates the class. The
        reading itself is `NavReader`, a class with its interface beside it; this line only
        keeps the entry point every caller already knows.
        """
        from vibey.infrastructure.gh.services.nav_reader import NavReader

        return NavReader().read(config_text)

    _IMPLIED_END_TAGS: dict[str, frozenset[str]] = {
        "li": frozenset({"li"}),
        "dt": frozenset({"dt", "dd"}),
        "dd": frozenset({"dt", "dd"}),
        "td": frozenset({"td", "th"}),
        "th": frozenset({"td", "th"}),
        "tr": frozenset({"td", "th", "tr"}),
        "option": frozenset({"option"}),
        "p": frozenset({"p"}),
    }

    @staticmethod
    def extract_main(page_html: str, sanitizer: ChapterSanitizerInterface | None = None) -> str:
        """The chapter body from a built page, as XHTML an EPUB reader will open.

        Anchored on <main>, <article>, or any element carrying role="main" -- the last is
        what the ProperDocs theme actually emits, discovered when the first dogfooded
        deploy refused every page. Site chrome is dropped because a book has no runtime and
        a printed page has nothing to click, and the markup that survives is rewritten for
        XML: a chapter is parsed as XHTML, and one `&para;` from a permalink anchor
        invalidates the entire package.

        ADR-0016 method of last resort, and the reason: the only decision a caller would ever
        vary here is already an injected seam -- `ChapterSanitizerInterface` judges what
        survives and writes it down -- and the walk itself is `MainExtractor`, a class with
        its interface beside it. A class wrapping these three lines would carry no state
        between calls and expose one method taking exactly these arguments: a namespace, not
        an object.
        """
        from vibey.infrastructure.gh.services.main_extractor import MainExtractor

        parser: MainExtractorInterface = MainExtractor(
            sanitizer if sanitizer is not None else ChapterSanitizer()
        )
        parser.feed(page_html)
        # Nothing more is coming, so anything still open is an omitted end tag rather than a
        # continuation. Closing before reading is what keeps the fragment parseable.
        parser.close()
        body = "".join(parser.out).strip()
        if not body:
            raise BookError(
                'page has no <main>, <article>, or role="main" element to take a chapter from'
            )
        return body

    DEFAULT_TRIM_WIDTH = "6in"

    DEFAULT_TRIM_HEIGHT = "9in"

    DEFAULT_MARGIN_TOP = "0.75in"

    DEFAULT_MARGIN_BOTTOM = "0.75in"

    DEFAULT_MARGIN_OUTSIDE = "0.5in"

    DEFAULT_GUTTER = "0.5in"

    DEFAULT_FONT_SIZE = "11pt"

    DEFAULT_LINE_HEIGHT = "1.5"

    DEFAULT_FONT_FAMILY = "Georgia, serif"

    DEFAULT_CODE_FONT_FAMILY = "monospace"

    DEFAULT_RUNNING_HEAD_LENGTH = 60

    _LENGTH = re.compile(r"(\d+(?:\.\d+)?|\.\d+)(in|mm|cm|q|pt|pc|px|em|rem|%)?", re.IGNORECASE)

    _TRIM = re.compile(r"\s*(.+?)\s*[x×]\s*(\d.*|\.\d.*)", re.IGNORECASE)

    _UNSAFE_IN_CSS = re.compile(r"[{};<>\\\x00-\x1f\x7f]")

    _CSS_STRING_ESCAPE = re.compile(r"[\"\\<>\x00-\x1f\x7f]")

    _CODE_ELEMENT = re.compile(r"(<code\b[^>]*>)(.*?)(</code>)", re.DOTALL)

    _MARKUP = re.compile(r"(<[^>]*>)")

    _CODE_BREAK_AFTER = re.compile(r"([/._:])(?=\w)")

    DEFAULT_EPUB_CSS = """body{font-family:Georgia,serif;line-height:1.55;margin:1em}
h1,h2,h3{font-family:Georgia,serif;line-height:1.2}
pre{white-space:pre-wrap;font-size:.85em;background:#f4f4f4;padding:.75em}
code{font-size:.9em}
table{border-collapse:collapse;width:100%}
td,th{border:1px solid #999;padding:.35em;text-align:left;vertical-align:top}
nav ol{list-style:none;padding-left:1em}
nav span{display:block;font-weight:bold;margin-top:.5em}
"""

    _BOOK_IDENTITY_NAMESPACE = uuid.uuid5(
        uuid.NAMESPACE_URL,
        "https://github.com/the-vibey-project/vibey/tree/main/src/vibey_tools/gh",
    )

    _LANGUAGE_TAG = re.compile(r"[A-Za-z]{1,8}(?:-[A-Za-z0-9]{1,8})*")

    @staticmethod
    def build_book(
        site_dir: Path,
        config_text: str,
        output_dir: Path,
        meta: dict[str, str],
        sanitizer: ChapterSanitizerInterface | None = None,
        *,
        interior: PrintInteriorInterface | None = None,
        package: EpubPackageInterface | None = None,
        docx_writer: DocxWriterInterface | None = None,
    ) -> dict[str, Path]:
        """Build book.epub, book-print.html and book.docx from a built site and its nav.

        Returns the paths written. Raises BookError with the missing piece named when a nav
        chapter has no built page — a book silently missing a chapter is worse than no book.
        `interior` is the print layout (its trim, margins and type are its constructor's
        parameters), `package` the EPUB writer, and `docx_writer` the editable Word writer;
        all default to the standard ones.

        ADR-0016 method of last resort, and the reason: this is a one-shot pipeline with
        nothing to remember between calls, and every substitutable decision in it -- how a
        chapter's markup is judged and rewritten, how the interior is laid out, how the EPUB
        is written -- is an injected seam. A class around the rest would take these same
        arguments in a constructor and offer one method. It is also the package's published
        entry point, called from `cli.py`, so the shape is load-bearing past this module.
        """
        from vibey.infrastructure.gh.services.epub_package import EpubPackage
        from vibey.infrastructure.gh.services.print_interior import PrintInterior

        if "title" not in meta or not meta["title"]:
            raise BookError("book metadata needs at least a title")
        if "author" not in meta or not meta["author"]:
            raise BookError("book metadata needs an author")
        language = meta.get("language", "en")
        if not Book._LANGUAGE_TAG.fullmatch(language):
            raise BookError(f"language {language!r} is not a language tag such as en or en-GB")
        now = datetime.datetime.now(datetime.UTC)
        published = now.date()
        if meta.get("date"):
            try:
                published = datetime.date.fromisoformat(meta["date"])
            except ValueError:
                raise BookError(
                    f"date {meta['date']!r} is not a calendar date such as 2026-09-18"
                ) from None
        chapters = Book.chapters_from_nav(config_text)
        bodies: dict[str, str] = {}
        for chapter in chapters:
            page = site_dir / chapter.site_page
            if not page.is_file():
                raise BookError(f"nav names {chapter.source} but the built site has no {page}")
            bodies[chapter.slug] = Book.extract_main(page.read_text(encoding="utf-8"), sanitizer)

        output_dir.mkdir(parents=True, exist_ok=True)
        epub_path = output_dir / "book.epub"
        epub = package if package is not None else EpubPackage()
        epub.write(epub_path, {**meta, "date": published.isoformat()}, chapters, bodies, now)

        layout = interior if interior is not None else PrintInterior()
        print_path = output_dir / "book-print.html"
        print_path.write_text(
            layout.render(meta, chapters, bodies, published.year), encoding="utf-8"
        )
        docx_path = output_dir / "book.docx"
        selected_docx = docx_writer if docx_writer is not None else DocxWriter()
        selected_docx.write(
            docx_path,
            title=meta["title"],
            author=meta["author"],
            blocks=Book.build_docx_blocks(meta, chapters, bodies, published.year),
            page_width_twips=8640,
            page_height_twips=12960,
        )
        return {"epub": epub_path, "print_html": print_path, "docx": docx_path}

    @staticmethod
    def build_docx_blocks(
        meta: Mapping[str, str],
        chapters: Sequence[BookChapter],
        bodies: Mapping[str, str],
        year: int,
    ) -> tuple[DocxInterface.DocxBlock, ...]:
        """Build the editable book's front matter, contents and chapter blocks.

        This is a stateless assembly façade, not a second renderer: the chapter markup is
        still the sanitized HTML already used by EPUB and print HTML, then ``HtmlToDocx``
        maps that shared source to Word's semantic blocks.
        """
        blocks: list[DocxInterface.DocxBlock] = []
        if meta.get("subtitle"):
            blocks.append(
                {
                    "kind": "paragraph",
                    "style": "Subtitle",
                    "center": True,
                    "runs": ({"text": meta["subtitle"]},),
                }
            )
        blocks.extend(
            (
                {"kind": "page_break"},
                {
                    "kind": "paragraph",
                    "runs": (
                        {"text": f"Copyright © {year} {meta['author']}. All rights reserved."},
                    ),
                },
                {"kind": "paragraph", "runs": ({"text": meta.get("publisher", meta["author"])},)},
                {"kind": "page_break"},
                {"kind": "heading", "level": 1, "runs": ({"text": "Table of Contents"},)},
            )
        )
        for chapter in chapters:
            blocks.append(
                {
                    "kind": "number",
                    "level": max(0, min(8, chapter.depth)),
                    "runs": ({"text": chapter.title},),
                }
            )
        converter = HtmlToDocx()
        previous_sections: tuple[str, ...] = ()
        for chapter in chapters:
            blocks.append({"kind": "page_break"})
            if chapter.sections and chapter.sections != previous_sections:
                blocks.append(
                    {"kind": "heading", "level": 2, "runs": ({"text": chapter.sections[-1]},)}
                )
            blocks.append({"kind": "heading", "level": 1, "runs": ({"text": chapter.title},)})
            blocks.extend(converter.convert(bodies[chapter.slug], leading_title=chapter.title))
            previous_sections = chapter.sections
        return tuple(blocks)
