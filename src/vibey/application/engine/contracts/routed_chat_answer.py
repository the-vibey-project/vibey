# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RoutedChatAnswer:
    """A sovereign loop's answer and which seat gave it (#520).

    There is deliberately no completion, success or capacity field, and no `resets_at`."""

    value: Mapping[str, object]
    loop_id: str
    engine_id: str
    seat: str
    model: str
    run_id: str
