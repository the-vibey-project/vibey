# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1628: the published paper.pdf is a PDF and paper.docx is the paper."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.services.paper import Paper
from vibey.infrastructure.gh.services.paper_artifact_check import PaperArtifactCheck

ROOT = Path(__file__).resolve().parents[3]
SOURCE = """# A Demo Paper

**Abstract.** We present a *small* demo of `one` [thing](https://example.org) and more words.

## Introduction

Text.
"""
PDF = b"%PDF-1.5\n" + b"0" * 2000 + b"\n%%EOF\n"


def _site(tmp_path: Path, pdf: bytes = PDF, docx: bytes | None = None) -> tuple[Path, Path]:
    site = tmp_path / "site"
    site.mkdir()
    (site / "paper.pdf").write_bytes(pdf)
    (site / "paper.docx").write_bytes(
        Paper.render_docx(SOURCE, author="A") if docx is None else docx
    )
    source = tmp_path / "paper.md"
    source.write_text(SOURCE, encoding="utf-8")
    return site, source


def _rewrite(docx: bytes, name: str, content: str | None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(docx)) as old, zipfile.ZipFile(out, "w") as new:
        for item in old.namelist():
            if item != name:
                new.writestr(item, old.read(item))
            elif content is not None:
                new.writestr(item, content)
    return out.getvalue()


def test_a_well_formed_pair_passes(tmp_path: Path) -> None:
    assert PaperArtifactCheck().problems(*_site(tmp_path)) == ()


@pytest.mark.parametrize(
    ("pdf", "said"),
    [
        (b"<html>not a pdf</html>" + b"0" * 2000 + b"%%EOF", "paper.pdf does not start with %PDF-"),
        (b"%PDF-1.5\n" + b"0" * 2000, "paper.pdf has no %%EOF near its end"),
        (b"%PDF-1.5\n%%EOF", "paper.pdf is 14 bytes"),
    ],
)
def test_a_bad_pdf_is_named(tmp_path: Path, pdf: bytes, said: str) -> None:
    (found,) = PaperArtifactCheck().problems(*_site(tmp_path, pdf=pdf))
    assert found.startswith(said)


GOOD = Paper.render_docx(SOURCE, author="A")
TITLE_XML = "word/document.xml"


@pytest.mark.parametrize(
    ("docx", "said"),
    [
        (b"not a zip", "paper.docx is not a zip package"),
        (_rewrite(GOOD, "word/document.xml", None), "paper.docx has no word/document.xml"),
        (_rewrite(GOOD, "docProps/core.xml", "<a"), "paper.docx: docProps/core.xml is not XML"),
        (_rewrite(GOOD, "docProps/core.xml", "<a/>"), "paper.docx does not carry the title"),
        (
            _rewrite(GOOD, "word/document.xml", "<a/>"),
            "paper.docx does not carry the abstract",
        ),
    ],
    # Named, because a .docx is a zip stamped with the time it was built: ids taken from
    # the bytes differ between pytest-xdist workers that straddle a second.
    ids=["not-a-zip", "no-document", "core-not-xml", "no-title", "no-abstract"],
)
def test_a_bad_docx_is_named(tmp_path: Path, docx: bytes, said: str) -> None:
    (found,) = PaperArtifactCheck().problems(*_site(tmp_path, docx=docx))
    assert found.startswith(said)


def test_a_damaged_member_is_named(tmp_path: Path) -> None:
    stored = _rewrite(GOOD, "nothing", None)
    damaged = stored.replace(b"We present", b"We resent!")
    assert damaged != stored
    (found,) = PaperArtifactCheck().problems(*_site(tmp_path, docx=damaged))
    assert found.startswith("paper.docx is damaged")


def test_a_missing_file_is_left_to_the_presence_check(tmp_path: Path) -> None:
    site, source = _site(tmp_path)
    (site / "paper.pdf").unlink()
    (site / "paper.docx").unlink()
    assert PaperArtifactCheck().problems(site, source) == ()


def test_a_source_without_title_or_abstract_is_reported_or_skipped(tmp_path: Path) -> None:
    site, source = _site(tmp_path)
    source.write_text("no heading\n", encoding="utf-8")
    assert PaperArtifactCheck().problems(site, source) == ("paper.md has no `# Title` heading",)
    source.write_text("# A Demo Paper\n\nNo abstract.\n", encoding="utf-8")
    assert PaperArtifactCheck().problems(site, source) == ()


def test_the_real_paper_renders_to_a_docx_that_passes(tmp_path: Path) -> None:
    source = ROOT / "docs/paper.md"
    site = tmp_path
    (site / "paper.docx").write_bytes(
        Paper.render_docx(source.read_text(encoding="utf-8"), author="A")
    )
    assert PaperArtifactCheck().problems(site, source) == ()


def test_the_command_fails_on_a_truncated_pdf(tmp_path: Path, capsys) -> None:
    site, source = _site(tmp_path, pdf=b"%PDF-1.5\n" + b"0" * 2000)
    argv = ["release-surface-check", "--site-dir", str(site), "--paper"]
    assert Cli.main(argv) == 0, "without a source only presence is judged"
    assert Cli.main([*argv, "--paper-source", str(source)]) == 1
    assert "no %%EOF" in capsys.readouterr().err
    (site / "paper.pdf").write_bytes(PDF)
    assert Cli.main([*argv, "--paper-source", str(source), "--pdf-min-bytes", "99999"]) == 1
    assert Cli.main([*argv, "--paper-source", str(source)]) == 0
