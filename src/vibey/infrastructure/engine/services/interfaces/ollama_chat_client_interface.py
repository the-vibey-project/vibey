# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class OllamaChatClientInterface(Protocol):
    """Asks the local model one question whose answer is constrained to a JSON schema."""

    @property
    def base_url(self) -> str: ...

    @property
    def model(self) -> str: ...

    def context_window(self, prompt_chars: int) -> int:
        """The `num_ctx` a prompt of this many characters is sent with."""
        ...

    async def ask(
        self, system: str, user: str, schema: Mapping[str, object] | str
    ) -> dict[str, object]:
        """The model's answer as a JSON object, or ValueError when it is not one."""
        ...
