# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ContextEconomy` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.qwenloop.contracts.chat_message import ChatMessage


@runtime_checkable
class ContextEconomyInterface(Protocol):
    @classmethod
    def off(cls) -> ContextEconomyInterface: ...

    @staticmethod
    def fold_shell_output(text: str, head: int, tail: int) -> str:
        """The start and end of long output, with what was cut named. The end carries the verdict (a test run's failures, a build's error), so it gets more than the start."""
        ...

    @staticmethod
    def shape_result(
        name: str, result: Mapping[str, object], economy: ContextEconomyInterface
    ) -> dict[str, object]:
        """A tool's answer as the model is shown it: shell output folded, the rest as it was."""
        ...

    @staticmethod
    def tool_name(name: str) -> str:
        """A call's tool, without the namespace some chat templates put in front of it."""
        ...

    @staticmethod
    def mask_transcript(
        transcript: list[ChatMessage], keep_full: int, stub_writes: bool = ...
    ) -> list[ChatMessage]:
        """The transcript with what the model no longer needs shown in full reduced to stubs."""
        ...

    @staticmethod
    def expected_files(plan: str) -> tuple[str, ...]:
        """The files a work brief lists under its files heading, in order, none twice."""
        ...

    @staticmethod
    def ledger_note(
        expected: Sequence[str], written: Sequence[str], last_check: str | None
    ) -> str | None:
        """A few lines the model is shown at the end of every request: which planned files exist and how the last command ended. None when the plan names no files."""
        ...

    @staticmethod
    def composition(transcript: Sequence[ChatMessage]) -> dict[str, object]:
        """Estimated tokens of a request by what they are, for the event log: the system prompt and plan, the model's own turns, and each tool's results. Tuning needs this measured."""
        ...
