# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The soft stop: weaker than Stop, and outranked by it."""

from __future__ import annotations

from vibey.domain.claudeloop.models.prompt_now_command import PromptNowCommand
from vibey.domain.claudeloop.models.stop_command import StopCommand
from vibey.domain.claudeloop.models.wind_down_command import WindDownCommand
from vibey.domain.claudeloop.services.control import Control


def test_stop_outranks_a_wind_down_in_the_same_batch() -> None:
    """Someone who asked to stop now should not be made to wait for a natural
    break because a wind-down happened to arrive alongside it."""
    result = Control.stop_outranks([WindDownCommand(reason="rotate"), StopCommand()])
    assert result == [StopCommand()]


def test_a_wind_down_outranks_ordinary_commands() -> None:
    result = Control.stop_outranks([PromptNowCommand(text="hi"), WindDownCommand(reason="rotate")])
    assert result == [WindDownCommand(reason="rotate")]


def test_the_latest_wind_down_in_a_batch_wins() -> None:
    result = Control.stop_outranks(
        [WindDownCommand(reason="first"), WindDownCommand(reason="second")]
    )
    assert result == [WindDownCommand(reason="second")]


def test_the_default_reason_is_recorded_not_blank() -> None:
    assert WindDownCommand().reason == "operator"
