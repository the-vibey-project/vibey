# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Claude Agent SDK as the claudeloop adapters reach it: a live client held in memory,
the factory that builds it, and the session listing."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable, Iterable
from typing import Any


class InMemorySdkClient:
    """Records connects, prompts and disconnects; `receive_response` yields `messages`.

    `while_streaming` runs when a turn starts to stream, after the gateway has connected."""

    def __init__(
        self,
        messages: Iterable[Any] = (),
        *,
        while_streaming: Callable[[], None] | None = None,
    ) -> None:
        self._messages = list(messages)
        self._while_streaming = while_streaming
        self.connects = 0
        self.disconnects = 0
        self.queries: list[str] = []

    async def connect(self) -> None:
        self.connects += 1

    async def disconnect(self) -> None:
        self.disconnects += 1

    async def query(self, prompt: str) -> None:
        self.queries.append(prompt)

    async def receive_response(self) -> AsyncIterator[Any]:
        if self._while_streaming is not None:
            self._while_streaming()
        for message in self._messages:
            yield message


class InMemorySdkClientFactory:
    """Stands in for `ClaudeSDKClient`: hands out `client` and keeps each call's options."""

    def __init__(self, client: InMemorySdkClient) -> None:
        self.client = client
        self.options: list[Any] = []

    def __call__(self, *, options: Any) -> InMemorySdkClient:
        self.options.append(options)
        return self.client


class ScriptedSessionListing:
    """Stands in for `claude_agent_sdk.list_sessions`."""

    def __init__(self, *sessions: Any) -> None:
        self._sessions = list(sessions)
        self.calls: list[dict[str, Any]] = []

    def __call__(self, **kwargs: Any) -> list[Any]:
        self.calls.append(kwargs)
        return self._sessions[: kwargs.get("limit")]
