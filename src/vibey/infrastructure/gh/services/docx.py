# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from xml.sax.saxutils import escape

from vibey.infrastructure.gh.models.docx_types import DocxTypes
from vibey.infrastructure.gh.services.interfaces.docx_interface import DocxInterface
from vibey.infrastructure.gh.services.interfaces.docx_writer_interface import DocxWriterInterface


class Docx(DocxInterface):
    """A small dependency-free DOCX writer for the paper and book surfaces.

    ``vibey-gh`` deliberately has no runtime dependencies.  Pulling ``python-docx`` into
    every consuming repository just to publish an editable documentation copy would violate
    that contract, so this module writes the small OOXML vocabulary these exports need
    directly.  The result is an ordinary Word document: Word, LibreOffice and Pages can
    open it, while the richer PDF/EPUB renderers remain unchanged.
    """

    _W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    _R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

    _REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"

    _M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"

    _BLOCK_KINDS = frozenset(
        {
            "paragraph",
            "title",
            "subtitle",
            "heading",
            "bullet",
            "number",
            "code",
            "table",
            "page_break",
        }
    )

    _HEADING_STYLES = {1: "Heading1", 2: "Heading2", 3: "Heading3"}

    _MATH_REPLACEMENTS = (
        (r"\\mathrm\{([^{}]*)\}", r"\1"),
        (r"\\text\{([^{}]*)\}", r"\1"),
        (r"\\operatorname\{([^{}]*)\}", r"\1"),
        (r"\\mathsf\{([^{}]*)\}", r"\1"),
        (r"\\mathbb\{([^{}]*)\}", r"\1"),
        (r"\\mathbf\{([^{}]*)\}", r"\1"),
        (r"\\leq", "≤"),
        (r"\\geq", "≥"),
        (r"\\subseteq", "⊆"),
        (r"\\supseteq", "⊇"),
        (r"\\to", "→"),
        (r"\\Rightarrow", "⇒"),
        (r"\\left", ""),
        (r"\\right", ""),
        (r"\\infty", "∞"),
        (r"\\sum", "Σ"),
        (r"\\prod", "Π"),
        (r"\\forall", "∀"),
        (r"\\exists", "∃"),
        (r"\\land", "∧"),
        (r"\\lor", "∨"),
        (r"\\top", "⊤"),
        (r"\\bot", "⊥"),
        (r"\\models", "⊨"),
        (r"\\equiv", "≡"),
        (r"\\cup", "∪"),
        (r"\\cap", "∩"),
        (r"\\subset", "⊂"),
        (r"\\in", "∈"),
        (r"\\notin", "∉"),
        (r"\\neq", "≠"),
        (r"\\iff", "⇔"),
        (r"\\succeq", "⪰"),
        (r"\\preceq", "⪯"),
        (r"\\Delta", "Δ"),
        (r"\\Sigma", "Σ"),
        (r"\\phi", "φ"),
        (r"\\Phi", "Φ"),
        (r"\\rho", "ρ"),
        (r"\\sigma", "σ"),
        (r"\\times", "×"),
        (r"\\cdot", "·"),
        (r"\\cdots", "⋯"),
        (r"\\ldots", "…"),
        (r"\\,|\\;|\\!", ""),
    )

    @staticmethod
    def _xml_text(value: str) -> str:
        return escape(value, {'"': "&quot;", "'": "&apos;"})

    @staticmethod
    def _math_text(value: str) -> str:
        """Make common inline TeX readable in a Word math run.

        DOCX is an editable delivery format, but ``vibey-gh`` cannot add a TeX or MathJax
        dependency.  The exporter therefore uses Word's math run with a conservative,
        Unicode-normalised rendering of the commands found in the paper.  Unknown commands
        remain visible rather than being silently discarded.
        """
        text = value.strip()
        if text.startswith("$$") and text.endswith("$$"):
            text = text[2:-2].strip()
        elif text.startswith("$") and text.endswith("$"):
            text = text[1:-1].strip()
        text = text.replace(r"\\", "\n")
        for pattern, replacement in Docx._MATH_REPLACEMENTS:
            text = re.sub(pattern, replacement, text)
        text = re.sub(r"\\begin\{(?:cases|aligned|array)(?:\{[^}]*\})?\}", "", text)
        text = re.sub(r"\\end\{(?:cases|aligned|array)\}", "", text)
        text = re.sub(r"\\(?:qquad|quad|enspace|space)\b", "  ", text)
        text = text.replace(r"\{", "{").replace(r"\}", "}")
        text = re.sub(r"\{([^{}]*)\}", r"\1", text)
        return text.replace("\\", "")

    @staticmethod
    def _as_runs(value: object) -> tuple[Mapping[str, object], ...]:
        if isinstance(value, str):
            return ({"text": value},)
        if not isinstance(value, Sequence) or isinstance(value, (bytes, bytearray)):
            return ()
        runs: list[Mapping[str, object]] = []
        for item in value:
            if isinstance(item, str):
                runs.append({"text": item})
            elif isinstance(item, Mapping):
                runs.append(item)
        return tuple(runs)

    @staticmethod
    def _plain_runs(runs: Sequence[Mapping[str, object]]) -> str:
        return "".join(str(run.get("text", "")) for run in runs)

    @staticmethod
    def write_docx(
        path: Path,
        *,
        title: str,
        author: str,
        blocks: Sequence[DocxTypes.DocxBlock],
        page_width_twips: int = 12240,
        page_height_twips: int = 15840,
        writer: DocxWriterInterface | None = None,
    ) -> None:
        """Write one DOCX through an injectable writer.

        This façade is intentionally module-level: it is the stable publishing entry point,
        while ``DocxWriter`` owns the stateful OOXML serialization and has its interface
        beside it.
        """
        from vibey.infrastructure.gh.services.docx_writer import DocxWriter

        selected = writer if writer is not None else DocxWriter()
        selected.write(
            path,
            title=title,
            author=author,
            blocks=blocks,
            page_width_twips=page_width_twips,
            page_height_twips=page_height_twips,
        )
