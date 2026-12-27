# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Exit code translation for RunResult outcomes."""

from __future__ import annotations

from vibey.application.codexloop.contracts.run_result import RunResult
from vibey.cli.codexloop.services.asyncio_support import AsyncioSupport


def test_sysexit_for_success() -> None:
    """Successful run returns 0."""
    result = RunResult(success=True, reason="done", turns=3, thread_id="t1")
    assert AsyncioSupport.sysexit_for(result) == 0


def test_sysexit_for_stop() -> None:
    """Operator stop returns 130 (SIGINT-like)."""
    result = RunResult(success=False, reason="stop", turns=2, thread_id="t2")
    assert AsyncioSupport.sysexit_for(result) == 130


def test_sysexit_for_wind_down() -> None:
    """Wind-down returns 75 (EX_TEMPFAIL) to signal handoff."""
    result = RunResult(success=False, reason="wind-down: capacity", turns=5, thread_id="t3")
    assert AsyncioSupport.sysexit_for(result) == 75


def test_sysexit_for_generic_failure() -> None:
    """Any other failure returns 1."""
    result = RunResult(success=False, reason="error", turns=1, thread_id="t4")
    assert AsyncioSupport.sysexit_for(result) == 1
