# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The done-marker instruction a runner appends to its prompt."""

from __future__ import annotations

from vibey.application.runners.services.completion import Completion


def test_the_prompt_comes_first_and_the_marker_is_the_instructed_final_line() -> None:
    text = Completion.with_done_marker_instruction("build the thing", "RUNNER_DONE")
    assert text.startswith("build the thing\n\n---\n")
    assert "end your final message with this exact line on its own: RUNNER_DONE\n" in text
    assert "do NOT include that line" in text


def test_each_runner_supplies_its_own_marker() -> None:
    assert "ONE_DONE" in Completion.with_done_marker_instruction("p", "ONE_DONE")
    assert "ONE_DONE" not in Completion.with_done_marker_instruction("p", "TWO_DONE")
