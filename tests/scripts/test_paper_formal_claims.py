# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Each way a formal claim can go unaccounted for turns `scripts/paper_formal_claims.py` red."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.paper_formal_claims import PaperFormalClaims

PAPER = """# A paper

\\begin{invariant}[No loss]
Nothing is lost.
\\end{invariant}

\\begin{theorem}[Termination]
It halts.
\\end{theorem}

The bound holds only for one worker,
and more workers are not tested.
"""

CHECKED = """[[claim]]
name = "No loss"
kind = "invariant"
status = "checked"
tests = ["tests/test_a.py::test_no_loss", "tests/test_a.py::TestMachine", "tests/test_a.py::TestCase::test_in"]
"""

NARROWED = """[[claim]]
name = "Termination"
kind = "theorem"
status = "narrowed"
limit = "The bound holds only for one worker, and more workers are not tested."
"""

TESTS = """def test_no_loss():
    pass


class _Machine:
    pass


TestMachine = _Machine


class TestCase:
    async def test_in(self):
        pass
"""


def _check(tmp_path: Path, manifest: str, paper: str = PAPER) -> tuple[int, str]:
    (tmp_path / "tests").mkdir(exist_ok=True)
    (tmp_path / "tests" / "test_a.py").write_text(TESTS)
    (tmp_path / "paper.md").write_text(paper)
    (tmp_path / "claims.toml").write_text(manifest)
    claims = PaperFormalClaims(tmp_path / "paper.md", tmp_path / "claims.toml", tmp_path)
    rows = claims.rows()
    return claims.exit_code(rows), claims.render(rows)


def test_a_paper_whose_every_claim_is_accounted_for_passes(tmp_path: Path) -> None:
    code, text = _check(tmp_path, CHECKED + NARROWED)
    assert code == 0, text
    assert text.count("PASS") == 2


@pytest.mark.parametrize(
    ("manifest", "said"),
    [
        (CHECKED, "not listed"),
        (CHECKED.replace('test_no_loss"', 'test_gone"') + NARROWED, "test_gone"),
        (
            CHECKED.replace("tests/test_a.py::TestMachine", "tests/none.py::test_x") + NARROWED,
            "none.py",
        ),
        (
            CHECKED.replace("tests/test_a.py::TestMachine", "tests/test_a.py::_Machine") + NARROWED,
            "_Machine",
        ),
        (CHECKED.replace("tests/test_a.py::TestMachine", "../x.py::test_x") + NARROWED, "outside"),
        (CHECKED + NARROWED.replace("one worker, and", "two workers, and"), "limit sentence"),
        (CHECKED + NARROWED.replace("limit = ", "other = "), "limit sentence"),
        (CHECKED.split("tests =")[0] + NARROWED, "names no test"),
        (CHECKED.replace('"checked"', '"trusted"') + NARROWED, "status"),
        (CHECKED.replace('"invariant"', '"theorem"') + NARROWED, "kind"),
        (CHECKED + NARROWED + CHECKED, "listed twice"),
        (CHECKED + NARROWED + CHECKED.replace("No loss", "Gone"), "no such block"),
    ],
)
def test_each_gap_fails_and_is_named(tmp_path: Path, manifest: str, said: str) -> None:
    code, text = _check(tmp_path, manifest)
    assert code == 1
    assert said in text


def test_a_paper_with_no_formal_block_is_not_a_pass(tmp_path: Path) -> None:
    code, text = _check(tmp_path, "", paper="# Empty\n")
    assert code == 1
    assert "no formal block" in text


def test_the_command_exits_with_the_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _check(tmp_path, CHECKED)
    argv = [
        "check",
        "--paper",
        str(tmp_path / "paper.md"),
        "--manifest",
        str(tmp_path / "claims.toml"),
    ]
    assert PaperFormalClaims.main([*argv, "--root", str(tmp_path)]) == 1
    assert "FAIL" in capsys.readouterr().out
