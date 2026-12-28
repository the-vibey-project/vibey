# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1599: a channel site holds one paper and one book, or the docs job fails."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.services.release_surface_check import ReleaseSurfaceCheck

ROOT = Path(__file__).resolve().parents[3]
PAPER = ("paper.pdf", "paper.docx")
BOOK = ("book.pdf", "book.epub", "book.docx", "book-print.html")
WORKFLOWS = (
    ROOT / ".github/workflows/release-surfaces.yml",
    ROOT / "src/vibey/infrastructure/gh/templates/workflows/release-surfaces.yml",
)


def site(root: Path, *names: str) -> Path:
    for name in names:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("x", encoding="utf-8")
    return root


def test_a_site_with_one_paper_and_one_book_passes(tmp_path: Path) -> None:
    built = site(tmp_path, *PAPER, *BOOK)

    assert ReleaseSurfaceCheck().problems(built, paper=True, book=True) == ()


@pytest.mark.parametrize("name", PAPER + BOOK)
def test_each_missing_or_empty_surface_is_named(tmp_path: Path, name: str) -> None:
    built = site(tmp_path, *PAPER, *BOOK)
    (built / name).unlink()
    assert ReleaseSurfaceCheck().problems(built, paper=True, book=True) == (f"{name} is missing",)

    (built / name).write_text("", encoding="utf-8")
    assert ReleaseSurfaceCheck().problems(built, paper=True, book=True) == (f"{name} is empty",)


def test_a_second_copy_anywhere_on_the_site_is_a_second_paper(tmp_path: Path) -> None:
    built = site(tmp_path, *PAPER, "tenant/paper.pdf")

    assert ReleaseSurfaceCheck().problems(built, paper=True, book=False) == (
        "more than one paper.pdf: tenant/paper.pdf",
    )


def test_no_file_under_docs_takes_the_name_of_a_release_surface() -> None:
    """The site is built from `docs/`, so such a file would be a second paper or book there,
    and the first anyone would hear of it is a release whose site is not published."""
    taken = [
        path.relative_to(ROOT).as_posix()
        for name in ReleaseSurfaceCheck.PAPER + ReleaseSurfaceCheck.BOOK
        for path in (ROOT / "docs").rglob(name)
    ]

    assert taken == []


def test_only_what_the_project_publishes_is_expected(tmp_path: Path) -> None:
    built = site(tmp_path, *BOOK)

    assert ReleaseSurfaceCheck().problems(built, paper=False, book=True) == ()


def test_the_command_passes_fails_and_refuses_an_empty_question(tmp_path: Path, capsys) -> None:
    built = str(site(tmp_path, *PAPER))

    assert Cli.main(["release-surface-check", "--site-dir", built, "--paper"]) == 0
    assert "release surfaces are complete" in capsys.readouterr().out
    assert Cli.main(["release-surface-check", "--site-dir", built, "--book"]) == 1
    assert "book.pdf is missing" in capsys.readouterr().err
    assert Cli.main(["release-surface-check", "--site-dir", built]) == 2
    assert Cli.main(["release-surface-check", "--site-dir", built + "/none", "--paper"]) == 1


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=("installed", "template"))
def test_the_docs_job_checks_after_it_builds_and_before_it_uploads(workflow: Path) -> None:
    steps = yaml.safe_load(workflow.read_text(encoding="utf-8"))["jobs"]["docs"]["steps"]
    runs = [step.get("run", "") for step in steps]
    check = next(i for i, run in enumerate(runs) if "release-surface-check --site-dir" in run)
    build = next(i for i, run in enumerate(runs) if "vibey-gh book --site-dir" in run)
    upload = next(i for i, s in enumerate(steps) if "upload-artifact" in s.get("uses", ""))

    assert build < check < upload
    assert "::warning::release surfaces were not checked" in runs[check]
    assert "--paper-source docs/paper.md" in runs[check]
    assert not steps[check].get("continue-on-error")
