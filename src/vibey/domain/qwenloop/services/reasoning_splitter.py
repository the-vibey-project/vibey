# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Splits an inline `<think>...</think>` block off a reply (#897).

Qwen3 served without a reasoning parser puts its thinking in `content`, ahead of the answer.
It is kept for the run log and never parsed as a tool call or as the completion marker.
"""

from vibey.domain.qwenloop.services.interfaces.reasoning_splitter_interface import (
    ReasoningSplitterInterface,
)


class ReasoningSplitter(ReasoningSplitterInterface):
    _OPEN = "<think>"
    _CLOSE = "</think>"

    def split(self, content: str) -> tuple[str, str | None]:
        """Only a leading block, or everything before an orphaned closing tag (a template that
        opened the block in the prompt), is split off. Tags later in the answer are left
        alone: they may be part of a file being written."""
        stripped = content.lstrip()
        if stripped.startswith(self._OPEN):
            thought, closed, rest = stripped[len(self._OPEN) :].partition(self._CLOSE)
            return (rest.strip() if closed else ""), thought.strip() or None
        head, closed, rest = content.partition(self._CLOSE)
        if closed and self._OPEN not in head:
            return rest.strip(), head.strip() or None
        return content, None
