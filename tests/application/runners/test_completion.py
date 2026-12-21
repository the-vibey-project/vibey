"""The done-marker instruction a runner appends to its prompt."""

from __future__ import annotations

from vibey.application.runners.usecases import with_done_marker_instruction


def test_the_prompt_comes_first_and_the_marker_is_the_instructed_final_line() -> None:
    text = with_done_marker_instruction("build the thing", "RUNNER_DONE")
    assert text.startswith("build the thing\n\n---\n")
    assert "end your final message with this exact line on its own: RUNNER_DONE\n" in text
    assert "do NOT include that line" in text


def test_each_runner_supplies_its_own_marker() -> None:
    assert "ONE_DONE" in with_done_marker_instruction("p", "ONE_DONE")
    assert "ONE_DONE" not in with_done_marker_instruction("p", "TWO_DONE")
