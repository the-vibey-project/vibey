# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The root-docs link guard: no relative link in the README, and the canon linked from both fronts (#852)."""

from __future__ import annotations

from pathlib import Path

from scripts import check_root_docs_links as guard

REPO = "the-vibey-project/vibey"
CANON = (
    "[Doctrines](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey_tools/gh/docs/doctrines.md) "
    "[Constitution](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey_tools/gh/docs/constitution.md)"
)


def _tree(tmp_path: Path, readme: str, index: str) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text(readme, encoding="utf-8")
    (tmp_path / "docs" / "index.md").write_text(index, encoding="utf-8")
    return tmp_path


def test_passes_against_the_real_repository() -> None:
    assert guard.main([]) == 0


def test_fails_on_a_relative_link(tmp_path: Path, capsys) -> None:
    root = _tree(tmp_path, f"see [the guide](docs/guide.md)\n{CANON}\n", CANON)
    assert guard.main(["--root", str(root)]) == 1
    assert "docs/guide.md" in capsys.readouterr().out


def test_fails_when_the_canon_is_not_linked(tmp_path: Path, capsys) -> None:
    root = _tree(tmp_path, "nothing here\n", "nothing here\n")
    assert guard.main(["--root", str(root)]) == 1
    out = capsys.readouterr().out
    assert "doctrines.md" in out and "constitution.md" in out


def test_absolute_anchor_and_mail_links_are_not_relative(tmp_path: Path) -> None:
    text = "[a](https://example.org/x) [b](#top) [c](mailto:a@b.c)\n" + CANON
    root = _tree(tmp_path, text, CANON)
    assert guard.main(["--root", str(root)]) == 0


def test_links_inside_a_code_fence_are_ignored(tmp_path: Path) -> None:
    text = "```\n[shown](docs/x.md)\n```\n" + CANON
    root = _tree(tmp_path, text, CANON)
    assert guard.main(["--root", str(root)]) == 0


def test_absolutize_uses_tree_for_a_directory_and_blob_for_a_file(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "LICENSE").write_text("MIT", encoding="utf-8")
    checker = guard.RootDocsLinkChecker(tmp_path, REPO, "develop")
    out = checker.absolutize("[src](src) [lic](LICENSE) [anchor](LICENSE#top)")
    assert "(https://github.com/the-vibey-project/vibey/tree/develop/src)" in out
    assert "(https://github.com/the-vibey-project/vibey/blob/develop/LICENSE)" in out
    assert "(https://github.com/the-vibey-project/vibey/blob/develop/LICENSE#top)" in out


def test_absolutize_refuses_a_link_to_a_path_that_does_not_exist(tmp_path: Path) -> None:
    checker = guard.RootDocsLinkChecker(tmp_path, REPO, "develop")
    try:
        checker.absolutize("[gone](nope.md)")
    except ValueError as error:
        assert "nope.md" in str(error)
    else:
        raise AssertionError("a link to a missing path must be refused")
