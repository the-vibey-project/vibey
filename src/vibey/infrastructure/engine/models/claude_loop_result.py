# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ClaudeLoopResult:
    run_id: str
    run_dir: Path
    response: str
    # What the run actually cost. claudeloop writes a `cost_usd` on every
    # turn.completed event; before this existed the design path read
    # events.jsonl for the last assistant message and discarded the rest,
    # so DESIGN spend never reached the ledger and the budget brake --
    # which sums TurnCompleted and BudgetSpent -- computed zero for it.
    turns: int = 0
    cost_usd: float = 0.0
