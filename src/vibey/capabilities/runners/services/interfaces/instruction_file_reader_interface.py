# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.capabilities.runners.models.instruction_text import InstructionText


@runtime_checkable
class InstructionFileReaderInterface(Protocol):
    def read(
        self, cwd: Path, names: Sequence[str], max_bytes: int, *, budget_chars: int | None = ...
    ) -> InstructionText:
        """Reads `cwd/<name>` for each name, in order, and never any other path. A regular UTF-8
        file of at most `max_bytes` bytes is inlined whole under `## Repository instructions
        (<name>)`. A larger file is named with its size and never truncated. A symlink, a file
        that is not regular, bytes that are not UTF-8 and a file that cannot be opened are each
        named with the reason. A missing file is skipped and counted nowhere.

        With `budget_chars`, a file whose block, with the blank line before it, would not fit
        what the text before it leaves of `budget_chars` is named instead, with its size, as
        not fitting this loop's standing context; it is never cut. A line that names a file
        counts against the budget too. `None` (claudeloop) applies no budget."""
        ...
