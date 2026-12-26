# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a bench replays: the same opening and tool results every time."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BenchScript:
    system: str
    opening: str
    # (path, text) pairs, handed back in order as `read_file` results, then from the top.
    tool_results: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        if not self.tool_results:
            raise ValueError("a bench script needs at least one tool result")
