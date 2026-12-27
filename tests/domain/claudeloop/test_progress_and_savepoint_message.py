# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for progress-wait helpers and savepoint Conventional Commits messages."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from vibey.domain.claudeloop.models.continue_model import ContinueModel
from vibey.domain.claudeloop.models.progress_wait_config import ProgressWaitConfig
from vibey.domain.claudeloop.services.completion_support import CompletionSupport
from vibey.domain.claudeloop.services.loop_support import LoopSupport
from vibey.domain.claudeloop.services.savepoint_message import SavepointMessage
from vibey.domain.claudeloop.services.waiting import Waiting

NOW = datetime(2026, 8, 13, tzinfo=UTC)


def test_wait_only_heuristic() -> None:
    assert Waiting.is_wait_only_remaining_work(())
    assert Waiting.is_wait_only_remaining_work(("Wait for E2E suite", "still running flow 1"))
    assert not Waiting.is_wait_only_remaining_work(("Fix the login button",))


def test_progress_wait_backoff_clamps() -> None:
    cfg = ProgressWaitConfig(initial_seconds=30, factor=2.0, ceiling_seconds=300)
    at0 = Waiting.next_progress_wait_instant(now=NOW, streak=0, config=cfg)
    at10 = Waiting.next_progress_wait_instant(now=NOW, streak=10, config=cfg)
    assert (at0 - NOW).total_seconds() == 30
    assert (at10 - NOW).total_seconds() == 300


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"initial_seconds": 0}, "initial_seconds"),
        ({"factor": 0.5}, "factor"),
        ({"initial_seconds": 60, "ceiling_seconds": 30}, "ceiling_seconds"),
    ],
)
def test_progress_wait_config_rejects_invalid(kwargs: dict[str, float], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        ProgressWaitConfig(**kwargs)


def test_next_progress_wait_rejects_negative_streak() -> None:
    with pytest.raises(ValueError, match="streak"):
        Waiting.next_progress_wait_instant(now=NOW, streak=-1)


def test_decide_progress_delay_none_when_tree_changed() -> None:
    assert (
        LoopSupport.decide_progress_delay(
            verdict=ContinueModel(remaining_work=("Waiting for suite",)),
            tree_changed=True,
            now=NOW,
            streak=0,
        )
        is None
    )


def test_decide_progress_delay_when_wait_only() -> None:
    delay = LoopSupport.decide_progress_delay(
        verdict=ContinueModel(remaining_work=("Waiting for suite",)),
        tree_changed=False,
        now=NOW,
        streak=0,
    )
    assert delay is not None
    assert (delay.at - NOW).total_seconds() == 30


def test_format_savepoint_message() -> None:
    subject, body = SavepointMessage.format_savepoint_commit_message(
        run_id="run1",
        attempt=3,
        verdict_name="Continue",
        summary="Restarted Metro with EXPO_PUBLIC_E2E",
        remaining_work=("Wait for suite",),
        changed_paths=("mobile/app.json",),
        label="turn-3",
    )
    assert subject.startswith("chore(claudeloop): turn 3 —")
    assert "Run: run1" in body
    assert "Attempt: 3" in body
    assert "mobile/app.json" in body


def test_format_savepoint_truncates_long_subject() -> None:
    long_summary = "x" * 120
    subject, _body = SavepointMessage.format_savepoint_commit_message(
        run_id="run1",
        attempt=1,
        verdict_name="Continue",
        summary=long_summary,
        remaining_work=(),
        changed_paths=(),
        label="turn-1",
    )
    assert len(subject) == 72
    assert subject.endswith("…")


def test_format_savepoint_headline_from_path_when_summary_blank() -> None:
    subject, body = SavepointMessage.format_savepoint_commit_message(
        run_id="run1",
        attempt=2,
        verdict_name="Continue",
        summary="   \n  ",
        remaining_work=(),
        changed_paths=("mobile/src/App.tsx",),
        label="turn-2",
    )
    assert subject == "chore(claudeloop): turn 2 — App.tsx"
    assert "Summary:\n(none)" in body
    assert "Remaining work:\n- (none)" in body


def test_format_savepoint_fallback_headline_when_no_paths() -> None:
    subject, _body = SavepointMessage.format_savepoint_commit_message(
        run_id="run1",
        attempt=4,
        verdict_name="Continue",
        summary="",
        remaining_work=(),
        changed_paths=(),
        label="turn-4",
    )
    assert subject == "chore(claudeloop): turn 4 — workspace checkpoint"


def test_format_savepoint_skips_empty_path_basename() -> None:
    subject, _body = SavepointMessage.format_savepoint_commit_message(
        run_id="run1",
        attempt=5,
        verdict_name="Continue",
        summary="",
        remaining_work=(),
        changed_paths=("/", ""),
        label="turn-5",
    )
    assert subject == "chore(claudeloop): turn 5 — workspace checkpoint"


def test_empty_turn_soft_continue_then_blocked() -> None:
    first = CompletionSupport.evaluate(
        structured=None, output_text="", cost_usd=0.0, empty_turn_streak=0
    )
    assert isinstance(first, ContinueModel)
    third = CompletionSupport.evaluate(
        structured=None, output_text="", cost_usd=0.0, empty_turn_streak=2
    )
    from vibey.domain.claudeloop.models.blocked import Blocked

    assert isinstance(third, Blocked)
