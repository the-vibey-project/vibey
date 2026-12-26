# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree  # nosec B405 - parses the package this release just wrote

from vibey.infrastructure.gh.services.interfaces.paper_artifact_check_interface import (
    PaperArtifactCheckInterface,
)


class PaperArtifactCheck(PaperArtifactCheckInterface):
    """The published paper.pdf is a PDF and paper.docx is the paper's Word package (#1628).

    A file that is absent is left to `ReleaseSurfaceCheck`, which names it. The DOCX must
    carry the source's `# ` title and, when the source has a `**Abstract.**` paragraph, its
    first words.
    """

    PARTS = ("[Content_Types].xml", "word/document.xml", "docProps/core.xml")
    ABSTRACT_MARKER = "**Abstract.**"
    ABSTRACT_WORDS = 6
    _TITLE_TAG = "{http://purl.org/dc/elements/1.1/}title"
    _TEXT_TAG = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"

    def __init__(self, *, pdf_min_bytes: int = 1024, pdf_tail_bytes: int = 1024) -> None:
        self._pdf_min_bytes = pdf_min_bytes
        self._pdf_tail_bytes = pdf_tail_bytes

    def problems(self, site: Path, source: Path) -> tuple[str, ...]:
        text = source.read_text(encoding="utf-8")
        title = re.search(r"^#\s+(.+)$", text, re.MULTILINE)
        if title is None:
            return (f"{source.name} has no `# Title` heading",)
        found: list[str] = []
        pdf = site / "paper.pdf"
        if pdf.is_file():
            found += self._pdf(pdf.read_bytes())
        docx = site / "paper.docx"
        if docx.is_file():
            found += self._docx(docx.read_bytes(), title[1].strip(), self._abstract(text))
        return tuple(found)

    def _pdf(self, data: bytes) -> list[str]:
        if len(data) < self._pdf_min_bytes:
            return [f"paper.pdf is {len(data)} bytes; at least {self._pdf_min_bytes}"]
        if not data.startswith(b"%PDF-"):
            return ["paper.pdf does not start with %PDF-"]
        if b"%%EOF" not in data[-self._pdf_tail_bytes :]:
            return ["paper.pdf has no %%EOF near its end"]
        return []

    def _docx(self, data: bytes, title: str, opening: str) -> list[str]:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as package:
                damaged = package.testzip()
                if damaged:
                    return [f"paper.docx is damaged at {damaged}"]
                missing = [part for part in self.PARTS if part not in package.namelist()]
                if missing:
                    return [f"paper.docx has no {', '.join(missing)}"]
                parsed = {}
                for part in self.PARTS:
                    try:
                        # nosec B314 - the release's own package, parsed to be checked
                        parsed[part] = ElementTree.fromstring(package.read(part))  # nosec B314
                    except ElementTree.ParseError:
                        return [f"paper.docx: {part} is not XML"]
        except zipfile.BadZipFile:
            return ["paper.docx is not a zip package"]
        found = []
        carried = parsed["docProps/core.xml"].findtext(self._TITLE_TAG)
        if carried != title:
            found.append(f"paper.docx does not carry the title: {title}")
        body = "".join(node.text or "" for node in parsed["word/document.xml"].iter(self._TEXT_TAG))
        if self._flat(opening) not in self._flat(body):
            found.append(f"paper.docx does not carry the abstract: {opening}")
        return found

    def _abstract(self, text: str) -> str:
        """The first words of the abstract as a reader sees them, or "" when there is none."""
        for paragraph in text.split("\n\n"):
            if paragraph.lstrip().startswith(self.ABSTRACT_MARKER):
                plain = paragraph.replace(self.ABSTRACT_MARKER, "", 1)
                plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", plain)
                plain = re.sub(r"[*`_$]", "", plain)
                return " ".join(plain.split()[: self.ABSTRACT_WORDS])
        return ""

    @staticmethod
    def _flat(text: str) -> str:
        return "".join(text.split())
