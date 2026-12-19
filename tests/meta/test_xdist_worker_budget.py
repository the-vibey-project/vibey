# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The xdist worker count is the cores bounded by the database's connections, never a flat cap."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from tests.conftest import XdistWorkerBudget

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("max_connections", "cores", "expected"),
    [
        (100, 10, 10),  # 11 affordable, 10 cores: every core is used (the old cap left two idle)
        (100, 32, 11),  # a big machine on a default server: the connections bound it
        (400, 32, 32),  # a tuned server: the cores bound it
        (100, 4, 4),  # a CI runner
        (10, 8, 1),  # a tiny server still gets one worker
        (0, 8, 1),
        (100, 0, 1),
    ],
)
def test_the_bound_is_cores_or_connections_whichever_is_smaller(
    max_connections: int, cores: int, expected: int
) -> None:
    assert XdistWorkerBudget.bound(max_connections, cores) == expected


def test_an_unreachable_server_falls_back_to_the_old_cap() -> None:
    dead = XdistWorkerBudget("postgresql://nobody@127.0.0.1:1/postgres", 32)
    assert dead.limit() == XdistWorkerBudget.FALLBACK_CAP
    assert XdistWorkerBudget("postgresql://nobody@127.0.0.1:1/postgres", 3).limit() == 3


def test_the_default_addopts_no_longer_carry_a_flat_process_cap() -> None:
    table = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    addopts = table["tool"]["pytest"]["ini_options"]["addopts"]
    assert "-n auto" in addopts and "--maxprocesses" not in addopts


def test_the_budget_counts_what_other_sessions_already_hold(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The server is shared: 83 of 100 in use leaves room for one worker, not eleven."""

    class Busy(XdistWorkerBudget):
        async def _free_connections(self) -> int:
            return 100 - 83

    assert Busy("postgresql://x@127.0.0.1:1/postgres", 10).limit() == 1
