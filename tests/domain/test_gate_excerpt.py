# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What of a failed gate's output a repair is told."""

from vibey.domain.engine.services.gate_excerpt import GateExcerpt

PYTEST = """\
collected 3 items
tests/test_a.py ..F
=================================== FAILURES ===================================
______________________________ test_simultaneous _______________________________
    def test_simultaneous():
>       assert counted == 1
E       assert 2 == 1
---------- coverage: platform darwin, python 3.13 ----------
Name      Stmts   Miss  Cover
COVERAGE-TABLE-ROW      10      0   100%
=========================== short test summary info ============================
FAILED tests/test_a.py::test_simultaneous - assert 2 == 1
========================= 1 failed, 2 passed in 0.1s ===========================
"""


def test_a_pytest_failure_gives_the_assertion_not_the_coverage_table() -> None:
    """Selah #55: the brief was the tail of stdout, which stopped mid test name."""
    excerpt = GateExcerpt().of(PYTEST, "")

    assert "FAILED tests/test_a.py::test_simultaneous - assert 2 == 1" in excerpt
    assert "E       assert 2 == 1" in excerpt
    assert "COVERAGE-TABLE-ROW" not in excerpt


def test_a_long_failure_keeps_its_summary_and_its_last_lines() -> None:
    noisy = PYTEST.replace(">       assert counted == 1", "filler line\n" * 500)

    excerpt = GateExcerpt().of(noisy, "a warning", limit=600)

    assert "FAILED tests/test_a.py::test_simultaneous" in excerpt
    assert "E       assert 2 == 1" in excerpt
    assert len(excerpt) < 800
    assert "a warning" in excerpt


def test_other_output_is_the_tail_of_both_streams() -> None:
    assert GateExcerpt().of("out" * 10, "err" * 10, limit=6) == "errerr\n[stdout] outout"
    assert GateExcerpt().of("  ", "") == "(no output)"


def test_a_failures_header_without_a_summary_is_still_found() -> None:
    excerpt = GateExcerpt().of("=== ERRORS ===\nE   ImportError: nope\n", "")

    assert "E   ImportError: nope" in excerpt
