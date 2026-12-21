# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class RequestDeadlineInterface(Protocol):
    """How long one request to a local model may take, from what it sends and what it may
    write: reading the prompt and writing the answer each at a declared, measured rate."""

    floor_seconds: int

    @property
    def scaled(self) -> bool:
        """Whether the deadline scales with the request; without rates it is the floor."""
        ...

    def seconds(self, prompt_tokens: int, output_tokens: int) -> int:
        """Whole seconds for a request of `prompt_tokens` that may write `output_tokens`:
        the time to read the one and write the other at the declared rates, never under
        `floor_seconds`."""
        ...

    def explain(self, prompt_tokens: int, output_tokens: int) -> str:
        """The arithmetic behind `seconds`, in words a refusal can carry."""
        ...

    def basis(self, prompt_tokens: int, output_tokens: int) -> dict[str, Any]:
        """The figures behind `seconds`, for a record: whether it scaled, the floor, the
        two declared rates, and the prompt and output tokens it was computed from."""
        ...
