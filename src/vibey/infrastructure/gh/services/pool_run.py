# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.gh.services.interfaces.pool_run_interface import PoolRunInterface


@dataclass(frozen=True)
class PoolRun(PoolRunInterface):
    """One agent run in a turn pool, rebuilt the way the loop built its transcript.

    Each turn may carry `before` (messages the loop appended during that turn, ahead of the
    call that answered -- a retry prompt, say) and `after` (what it appended once the answer
    came: the assistant message, tool results, a continue prompt). Turn k's payload is the
    preamble, then `before` and `after` of every earlier turn, then its own `before`. A turn
    whose loop trimmed its history carries its whole payload as `messages` instead, because
    no sum of appendices reproduces a deletion.
    """

    run: str
    source: str
    tools: list[Any]
    preamble: list[Any]
    turns: list[dict[str, Any]]
    notes: tuple[str, ...] = ()

    def payload(self, index: int) -> list[Any]:
        if "messages" in self.turns[index]:
            return list(self.turns[index]["messages"])
        messages = list(self.preamble)
        for turn in self.turns[:index]:
            messages.extend(turn.get("before", []))
            messages.extend(turn.get("after", []))
        messages.extend(self.turns[index].get("before", []))
        return messages
