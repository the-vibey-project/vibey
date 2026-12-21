# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class RunProgress:
    run_id: UUID
    seq: int
    line: str

    def __post_init__(self) -> None:
        if self.seq < 1:
            raise ValueError(f"RunProgress.seq must be at least 1, got {self.seq}")
