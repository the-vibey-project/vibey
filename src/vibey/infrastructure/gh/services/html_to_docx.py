# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import html.parser
from collections.abc import Mapping, Sequence

from vibey.infrastructure.gh.models.docx_interface import DocxInterface
from vibey.infrastructure.gh.services.docx import Docx
from vibey.infrastructure.gh.services.interfaces.html_to_docx_interface import HtmlToDocxInterface


class HtmlToDocx(html.parser.HTMLParser, HtmlToDocxInterface):
    """Convert the sanitized chapter HTML into blocks the writer can serialize."""

    def __init__(self) -> None:
        self._blocks: list[DocxInterface.DocxBlock] = []
        self._current: list[Mapping[str, object]] = []
        self._current_kind: str | None = None
        self._current_level = 0
        self._pre = False
        self._pre_text: list[str] = []
        self._list_stack: list[str] = []
        self._bold = 0
        self._italic = 0
        self._code = 0
        self._links: list[str] = []
        self._table_rows: list[tuple[tuple[Mapping[str, object], ...], ...]] = []
        self._table_row: list[tuple[Mapping[str, object], ...]] = []
        self._cell: list[Mapping[str, object]] | None = None
        super().__init__(convert_charrefs=True)

    def convert(self, body: str, *, leading_title: str = "") -> Sequence[DocxInterface.DocxBlock]:
        self.reset()
        self.feed(body)
        self.close()
        self._flush()
        blocks = list(self._blocks)
        if leading_title and blocks and blocks[0].get("kind") == "heading":
            first = Docx._plain_runs(Docx._as_runs(blocks[0].get("runs", ())))
            if first.strip() == leading_title.strip():
                blocks.pop(0)
        return tuple(blocks)

    def reset(self) -> None:
        super().reset()
        self._blocks.clear()
        self._current.clear()
        self._current_kind = None
        self._current_level = 0
        self._pre = False
        self._pre_text.clear()
        self._list_stack.clear()
        self._bold = self._italic = self._code = 0
        self._links.clear()
        self._table_rows.clear()
        self._table_row.clear()
        self._cell = None

    def _run(self, text: str) -> Mapping[str, object]:
        run: dict[str, object] = {"text": text}
        if self._bold:
            run["bold"] = True
        if self._italic:
            run["italic"] = True
        if self._code or self._pre:
            run["code"] = True
        if self._links:
            run["href"] = self._links[-1]
            run["underline"] = True
        return run

    def _append(self, text: str) -> None:
        if not text:
            return
        target = self._cell if self._cell is not None else self._current
        target.append(self._run(text))

    def _flush(self) -> None:
        if not self._current_kind:
            return
        if self._current_kind == "code":
            text = "".join(self._pre_text)
            if text:
                self._blocks.append({"kind": "code", "text": text.rstrip("\n")})
        elif any(str(run.get("text", "")) for run in self._current):
            block: dict[str, object] = {"kind": self._current_kind, "runs": tuple(self._current)}
            if self._current_kind in {"heading", "bullet", "number"}:
                block["level"] = self._current_level
            self._blocks.append(block)
        self._current.clear()
        self._pre_text.clear()
        self._current_kind = None
        self._current_level = 0

    def _flush_cell(self) -> None:
        if self._cell is None:
            return
        self._table_row.append(tuple(self._cell))
        self._cell = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            if self._cell is None:
                self._flush()
            self._current_kind = "heading"
            self._current_level = min(3, int(tag[1]))
        elif tag in {"p", "div", "blockquote"} and self._cell is None and not self._pre:
            self._flush()
            self._current_kind = "paragraph"
        elif tag == "pre":
            if self._cell is None:
                self._flush()
            self._pre = True
            self._current_kind = "code"
        elif tag in {"ul", "ol"}:
            if self._cell is None:
                self._flush()
            self._list_stack.append(tag)
        elif tag == "li":
            if self._cell is None:
                self._flush()
            self._current_kind = (
                "number" if self._list_stack and self._list_stack[-1] == "ol" else "bullet"
            )
            self._current_level = max(0, len(self._list_stack) - 1)
        elif tag == "table" and self._cell is None:
            self._flush()
            self._table_rows.clear()
        elif tag == "tr":
            self._flush_cell()
            self._table_row = []
        elif tag in {"td", "th"}:
            self._flush_cell()
            self._cell = []
        elif tag == "a":
            href = dict(attrs).get("href") or ""
            self._links.append(href)
        elif tag in {"strong", "b"}:
            self._bold += 1
        elif tag in {"em", "i"}:
            self._italic += 1
        elif tag == "code":
            self._code += 1
        elif tag == "br":
            self._append("\n")
        elif tag == "img":
            alt = dict(attrs).get("alt") or "image"
            self._append(f"[Image: {alt}]")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "pre":
            self._pre = False
            self._flush()
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "blockquote", "li"}:
            if self._cell is None:
                self._flush()
        elif tag in {"ul", "ol"}:
            if self._list_stack:
                self._list_stack.pop()
        elif tag == "td" or tag == "th":
            self._flush_cell()
        elif tag == "tr":
            self._flush_cell()
            if self._table_row:
                self._table_rows.append(tuple(self._table_row))
                self._table_row = []
        elif tag == "table":
            self._flush_cell()
            if self._table_row:
                self._table_rows.append(tuple(self._table_row))
                self._table_row = []
            if self._table_rows:
                self._blocks.append({"kind": "table", "rows": tuple(self._table_rows)})
            self._table_rows.clear()
        elif tag == "a":
            if self._links:
                self._links.pop()
        elif tag in {"strong", "b"}:
            self._bold = max(0, self._bold - 1)
        elif tag in {"em", "i"}:
            self._italic = max(0, self._italic - 1)
        elif tag == "code":
            self._code = max(0, self._code - 1)

    def handle_data(self, data: str) -> None:
        if self._pre:
            self._pre_text.append(data)
        else:
            self._append(data)
