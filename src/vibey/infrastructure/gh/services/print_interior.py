# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import html as html_lib
import re
from collections.abc import Mapping, Sequence

from vibey.infrastructure.gh.models.book_chapter import BookChapter
from vibey.infrastructure.gh.models.book_error import BookError
from vibey.infrastructure.gh.services.book import Book
from vibey.infrastructure.gh.services.interfaces.print_interior_interface import (
    PrintInteriorInterface,
)
from vibey.infrastructure.gh.services.table_of_contents import TableOfContents


class PrintInterior(PrintInteriorInterface):
    """The paperback interior as one HTML document, for a headless browser to print.

    What a printed book needs and a web page never had: recto and verso pages with the
    gutter mirrored onto the binding side; a folio (page number) at the foot of every
    body page and none on the front matter or part openers; the chapter's title as the
    running head of its recto pages and its section's on the verso; justified,
    hyphenated text with widows and orphans held to three lines; and code blocks, tables
    and figures kept whole on a page wherever they fit.

    Chrome cannot copy a heading into a page margin (`string-set` and `running()` are
    not implemented), so every chapter gets a named page of its own whose margin boxes
    carry its title as a literal string. The same mechanism makes each chapter open on a
    fresh page.

    Its seam is declared beside it in `vibey_gh/interfaces/book_interface.py`, per
    ADR-0016.
    """

    def __init__(
        self,
        *,
        trim_width: str = Book.DEFAULT_TRIM_WIDTH,
        trim_height: str = Book.DEFAULT_TRIM_HEIGHT,
        margin_top: str = Book.DEFAULT_MARGIN_TOP,
        margin_bottom: str = Book.DEFAULT_MARGIN_BOTTOM,
        margin_outside: str = Book.DEFAULT_MARGIN_OUTSIDE,
        gutter: str = Book.DEFAULT_GUTTER,
        font_size: str = Book.DEFAULT_FONT_SIZE,
        line_height: str = Book.DEFAULT_LINE_HEIGHT,
        font_family: str = Book.DEFAULT_FONT_FAMILY,
        code_font_family: str = Book.DEFAULT_CODE_FONT_FAMILY,
        running_head_length: int = Book.DEFAULT_RUNNING_HEAD_LENGTH,
    ) -> None:
        self.trim_width = self._length("trim width", trim_width, "in")
        self.trim_height = self._length("trim height", trim_height, "in")
        self.margin_top = self._length("top margin", margin_top, "in")
        self.margin_bottom = self._length("bottom margin", margin_bottom, "in")
        self.margin_outside = self._length("outside margin", margin_outside, "in")
        self.gutter = self._length("gutter", gutter, "in")
        self.font_size = self._length("font size", font_size, "pt")
        self.line_height = self._length("line height", line_height, "")
        self.font_family = self._font_stack("font family", font_family)
        self.code_font_family = self._font_stack("code font family", code_font_family)
        if running_head_length < 1:
            raise BookError(f"running head length {running_head_length} must be at least 1")
        self.running_head_length = running_head_length

    @staticmethod
    def parse_trim(text: str) -> tuple[str, str]:
        """`6x9`, `5.5 x 8.5`, `148mmx210mm` -> (width, height). Bare numbers are inches."""
        match = Book._TRIM.fullmatch(text)
        if match is None:
            raise BookError(f"trim {text!r} is not WIDTHxHEIGHT, such as 6x9 or 148mmx210mm")
        width = PrintInterior._length("trim width", match.group(1), "in")
        height = PrintInterior._length("trim height", match.group(2), "in")
        return width, height

    @staticmethod
    def _length(name: str, value: str, bare_unit: str) -> str:
        match = Book._LENGTH.fullmatch(value.strip())
        if match is None:
            raise BookError(f"{name} {value!r} is not a length such as 0.5in, 12mm or 11pt")
        number, unit = match.groups()
        return f"{number}{(unit or bare_unit).lower()}"

    @staticmethod
    def _font_stack(name: str, value: str) -> str:
        stack = value.strip()
        if not stack or Book._UNSAFE_IN_CSS.search(stack):
            raise BookError(
                f"{name} {value!r} is not a CSS font stack"
                " (no braces, semicolons, angle brackets or backslashes)"
            )
        return stack

    def css(self) -> str:
        font, outside, gutter = self.font_family, self.margin_outside, self.gutter
        return "\n".join(
            (
                # The page box. A recto (right-hand) page binds on its left edge and a
                # verso on its right, so the gutter mirrors onto whichever side is inside;
                # Chrome makes the first page a recto, as a printed book's is.
                (
                    f"@page{{size:{self.trim_width} {self.trim_height};"
                    f"margin:{self.margin_top} {outside} {self.margin_bottom} {gutter};"
                    f"@top-center{{font-family:{font};font-size:9pt;font-style:italic}}"
                    f"@bottom-center{{content:counter(page);font-family:{font};font-size:9pt}}}}"
                ),
                f"@page :right{{margin-left:{gutter};margin-right:{outside}}}",
                f"@page :left{{margin-left:{outside};margin-right:{gutter}}}",
                # Front matter and part openers carry no folio and no running head.
                "@page front{@bottom-center{content:none}}",
                "@page part{@bottom-center{content:none}}",
                (
                    f"body{{font-family:{font};font-size:{self.font_size};"
                    f"line-height:{self.line_height};margin:0;text-align:justify;"
                    "hyphens:auto;-webkit-hyphens:auto;orphans:3;widows:3;overflow-wrap:break-word}"
                ),
                (
                    "h1,h2,h3,h4,h5,h6{text-align:left;hyphens:manual;-webkit-hyphens:manual;"
                    "break-after:avoid;break-inside:avoid}"
                ),
                "h1{font-size:20pt;line-height:1.2;margin:0 0 .75em}",
                "h2{font-size:14pt;margin:1.5em 0 .75em}",
                "h3{font-size:12pt;margin:1.25em 0 .5em}",
                (
                    f"pre,code,kbd,samp{{font-family:{self.code_font_family};"
                    "hyphens:manual;-webkit-hyphens:manual}"
                ),
                "code,kbd,samp{font-size:.9em}",
                "pre code{font-size:inherit}",
                (
                    "pre{white-space:pre-wrap;overflow-wrap:anywhere;text-align:left;"
                    "font-size:8.5pt;background:#f4f4f4;padding:.6em}"
                ),
                "pre,figure,img,svg{break-inside:avoid}",
                # A table may be taller than a page. Keeping the table itself whole is
                # what produced a blank lower half of the preceding page in the command
                # reference: Chrome moved the complete table to the next page. Let the
                # table fragment, keep each ordinary row together, and repeat the header
                # so a continued table remains readable on every page.
                "table{border-collapse:collapse;width:100%;font-size:9.5pt;break-inside:auto}",
                "thead{display:table-header-group}",
                "tfoot{display:table-footer-group}",
                "tr{break-inside:avoid}",
                # `break-word`, not `anywhere`: only `anywhere` lowers a cell's minimum
                # width, and an auto-width table then squeezes a narrow column down to a
                # letter a line ("Documen / t").
                (
                    "td,th{border:1pt solid #666;padding:.3em;text-align:left;vertical-align:top;"
                    "overflow-wrap:break-word}"
                ),
                "img,svg{max-width:100%;height:auto}",
                # Nothing on a printed page is clickable: a link is its words, in the ink
                # the rest of the sentence is printed in.
                "a{color:inherit;text-decoration:none}",
                ".chapter,.part{break-before:page}",
                ".title-page,.copyright-page,.toc{page:front;break-after:page}",
                ".part{page:part;break-after:page;text-align:center;padding-top:2.5in}",
                ".part h1{font-size:24pt;text-align:center}",
                ".part p{font-size:14pt;font-style:italic;text-align:center}",
                (
                    ".title-page{position:relative;box-sizing:border-box;display:flex;"
                    "flex-direction:column;align-items:center;justify-content:center;"
                    "overflow:hidden;text-align:center;padding:.45in .3in .55in;"
                    "color:#142338;background:linear-gradient(145deg,#f7f9fc,#edf2f8);"
                    "-webkit-print-color-adjust:exact;print-color-adjust:exact}"
                ),
                (
                    ".title-page:before{content:'';position:absolute;inset:.2in;"
                    "border:1px solid #c9d4e2;border-radius:12px;pointer-events:none}"
                ),
                (
                    ".title-page:after{content:'';position:absolute;width:3.4in;height:3.4in;"
                    "right:-1.55in;top:-1.25in;border-radius:50%;"
                    "background:rgba(45,123,154,.12);pointer-events:none}"
                ),
                ".title-mark{position:relative;z-index:1;width:1.3in;height:1.3in;margin:0 0 .22in}",
                ".title-mark svg{display:block;width:100%;height:100%}",
                (
                    ".title-kicker{position:relative;z-index:1;margin:0;color:#2d7b9a;"
                    "font-size:8.5pt;font-weight:bold;letter-spacing:.22em;"
                    "text-transform:uppercase}"
                ),
                ".title-rule{position:relative;z-index:1;width:1.25in;margin:.18in 0;border-top:1.5pt solid #2d7b9a}",
                ".title-rule--short{width:.55in;margin:.24in 0 .2in;border-top-color:#b07a3a}",
                (
                    ".title-page h1{position:relative;z-index:1;max-width:4.7in;margin:0;"
                    "font-size:31pt;line-height:1.08;text-align:center;letter-spacing:-.02em;"
                    "color:#142338}"
                ),
                (
                    ".title-page .title-subtitle{position:relative;z-index:1;max-width:4.2in;"
                    "margin:0;color:#52647a;font-size:13pt;line-height:1.35;"
                    "font-style:italic;text-align:center}"
                ),
                (
                    ".title-page .title-author{position:relative;z-index:1;margin:0;"
                    "font-size:12pt;font-weight:bold;letter-spacing:.04em;"
                    "text-align:center;color:#142338}"
                ),
                (
                    ".title-page .title-edition{position:relative;z-index:1;margin:.16in 0 0;"
                    "color:#68788b;font-size:8.5pt;letter-spacing:.12em;"
                    "text-transform:uppercase;text-align:center}"
                ),
                ".copyright-page{font-size:9pt;padding-top:5in;text-align:left}",
                ".toc ol{list-style:none;padding-left:0;text-align:left}",
                ".toc ol ol{padding-left:1.25em}",
                ".toc li{margin:.2em 0}",
                ".toc span{display:block;font-weight:bold;margin-top:.6em}",
            )
        )

    def render(
        self,
        meta: Mapping[str, str],
        chapters: Sequence[BookChapter],
        bodies: Mapping[str, str],
        year: int,
    ) -> str:
        e = html_lib.escape
        rules = [self.css()]
        body: list[str] = []
        previous: tuple[str, ...] = ()
        for number, chapter in enumerate(chapters, start=1):
            opened = TableOfContents.opening(previous, chapter.sections)
            if opened:
                headings = f"<h1>{e(opened[0])}</h1>" + "".join(
                    f"<p>{e(heading)}</p>" for heading in opened[1:]
                )
                body.append(f'<section class="part">{headings}</section>')
            previous = chapter.sections
            page = f"c{number}"
            verso = chapter.sections[-1] if chapter.sections else meta["title"]
            rules.append(
                f"@page {page}:left{{@top-center{{content:{self._running_head(verso)}}}}}\n"
                f"@page {page}:right{{@top-center{{content:"
                f"{self._running_head(chapter.title)}}}}}"
            )
            body.append(
                f'<section class="chapter" id="{chapter.slug}" style="page:{page}">'
                f"{self._breakable(bodies[chapter.slug])}</section>"
            )
        contents = TableOfContents(chapters).ordered_list(lambda chapter: f"#{chapter.slug}")
        subtitle = (
            f'<p class="title-subtitle">{e(meta["subtitle"])}</p>' if meta.get("subtitle") else ""
        )
        edition = f"Edition {e(meta['edition'])} · " if meta.get("edition") else ""
        title_page = (
            '<section class="title-page">'
            '<div class="title-mark" aria-hidden="true">'
            '<svg viewBox="0 0 160 160" xmlns="http://www.w3.org/2000/svg">'
            '<defs><linearGradient id="title-gradient" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#2d7b9a"/><stop offset="1" stop-color="#b07a3a"/>'
            "</linearGradient></defs>"
            '<circle cx="80" cy="80" r="60" fill="none" stroke="#c9d4e2" stroke-width="2"/>'
            '<path d="M28 92c25-48 56-48 104 0" fill="none" stroke="url(#title-gradient)" stroke-width="8" stroke-linecap="round"/>'
            '<path d="M42 112c19-28 38-28 76 0" fill="none" stroke="#142338" stroke-width="5" stroke-linecap="round"/>'
            '<circle cx="80" cy="48" r="11" fill="#b07a3a"/>'
            "</svg></div>"
            '<p class="title-kicker">Documentation edition</p>'
            '<div class="title-rule" aria-hidden="true"></div>'
            f"<h1>{e(meta['title'])}</h1>{subtitle}"
            '<div class="title-rule title-rule--short" aria-hidden="true"></div>'
            f'<p class="title-author">{e(meta["author"])}</p>'
            f'<p class="title-edition">{edition}Complete reference · {year}</p>'
            "</section>"
        )
        stylesheet = "\n".join(rules)
        return (
            "<!DOCTYPE html>\n"
            f'<html lang="{e(meta.get("language", "en"))}"><head><meta charset="utf-8">'
            f"<title>{e(meta['title'])}</title><style>\n{stylesheet}\n</style></head><body>\n"
            f"{title_page}\n"
            f'<section class="copyright-page"><p>Copyright &#169; {year} {e(meta["author"])}.'
            f" All rights reserved.</p><p>{e(meta.get('publisher', meta['author']))}</p>"
            "</section>\n"
            f'<nav class="toc"><h1>Table of Contents</h1>\n{contents}\n</nav>\n'
            + "\n".join(body)
            + "\n</body></html>\n"
        )

    @staticmethod
    def _breakable(body: str) -> str:
        """`body` with a line-break opportunity after each `/`, `.`, `_` and `:` in code.

        A path such as `infrastructure/config_loader.py` has no break opportunity in it,
        so justified text had to stretch the whole line before it into a row of gaps
        ("tested                    in"). A `<wbr>` breaks nothing unless the line needs
        it, and only text between tags is touched -- never a tag or its attributes.
        """

        def one(element: re.Match[str]) -> str:
            pieces = Book._MARKUP.split(element.group(2))
            pieces[::2] = [Book._CODE_BREAK_AFTER.sub(r"\1<wbr>", text) for text in pieces[::2]]
            return element.group(1) + "".join(pieces) + element.group(3)

        return Book._CODE_ELEMENT.sub(one, body)

    def _running_head(self, text: str) -> str:
        """`text` as a CSS string, cut at a word to fit one line of the page head."""
        if len(text) > self.running_head_length:
            cut = text[: self.running_head_length].rsplit(" ", 1)[0]
            text = cut.rstrip(" ,;:—–-") + "…"
        return '"' + Book._CSS_STRING_ESCAPE.sub(lambda m: f"\\{ord(m.group()):x} ", text) + '"'
