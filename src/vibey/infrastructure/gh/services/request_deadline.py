# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
    RequestDeadlineInterface,
)


@dataclass(frozen=True)
class RequestDeadline(RequestDeadlineInterface):
    """How long one request may take: the time to read its prompt and write its answer.

    PR #1312's review gave no verdict on a fixed 600s. The model was free -- nothing else
    asked it anything in those twenty minutes -- and its first part, a 46,222-token prompt,
    took 145s to read; then it reasoned for the remaining 455s at 22.5 tokens/s, ~9,950
    tokens, and was cut off unfinished (the operator's host's Ollama log, 2026-10-01). A
    request's work grows with what it sends and what it may write, so its deadline does
    too: `prompt_tokens / prompt_tokens_per_second + output_tokens /
    output_tokens_per_second`, never under `floor_seconds` -- the fixed timeout it had
    before. With both rates 0 it IS that fixed timeout. The rates are declared
    (`[pr_automation.fallback]`), measured on the host that serves the model, never assumed.
    (`RequestDeadlineInterface`, by shape: a frozen dataclass cannot inherit a protocol's
    read-only properties.)
    """

    floor_seconds: int = 600
    prompt_tokens_per_second: int = 0
    output_tokens_per_second: int = 0

    def __post_init__(self) -> None:
        for name in ("floor_seconds", "prompt_tokens_per_second", "output_tokens_per_second"):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{name} must be a whole number, never negative")
        if (self.prompt_tokens_per_second == 0) != (self.output_tokens_per_second == 0):
            raise ValueError(
                "prompt_tokens_per_second and output_tokens_per_second are both set, or both 0"
            )

    @property
    def scaled(self) -> bool:
        return self.prompt_tokens_per_second > 0

    def _work(self, prompt_tokens: int, output_tokens: int) -> tuple[float, float]:
        return (
            prompt_tokens / self.prompt_tokens_per_second,
            output_tokens / self.output_tokens_per_second,
        )

    def seconds(self, prompt_tokens: int, output_tokens: int) -> int:
        if not self.scaled:
            return self.floor_seconds
        read, write = self._work(prompt_tokens, output_tokens)
        return max(self.floor_seconds, math.ceil(read + write))

    def explain(self, prompt_tokens: int, output_tokens: int) -> str:
        if not self.scaled:
            return f"the fixed timeout_seconds ({self.floor_seconds}s)"
        read, write = self._work(prompt_tokens, output_tokens)
        return (
            f"~{prompt_tokens} prompt tokens read at {self.prompt_tokens_per_second}/s"
            f" ({read:.0f}s) and up to {output_tokens} tokens of reasoning and answer written"
            f" at {self.output_tokens_per_second}/s ({write:.0f}s), never under"
            f" timeout_seconds ({self.floor_seconds}s)"
        )

    def basis(self, prompt_tokens: int, output_tokens: int) -> dict[str, Any]:
        return {
            "scaled": self.scaled,
            "floor_seconds": self.floor_seconds,
            "prompt_tokens_per_second": self.prompt_tokens_per_second,
            "output_tokens_per_second": self.output_tokens_per_second,
            "prompt_tokens": prompt_tokens,
            "output_tokens": output_tokens,
        }
