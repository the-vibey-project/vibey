# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Anthropic SDK and the API gateway as `claudeloop api` uses them, held in memory."""

from __future__ import annotations

from typing import Any


class InMemoryAnthropicClient:
    """A scripted SDK surface. `replies` maps a method path (`messages.create`,
    `messages.with_raw_response.create`) to what it returns, or an exception to raise.
    Attributes resolve segment by segment, as on the real client; every call is kept."""

    def __init__(self, replies: dict[str, Any] | None = None, *, prefix: str = "") -> None:
        self._replies = replies if replies is not None else {}
        self._prefix = prefix
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._root_calls = self.calls

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        path = f"{self._prefix}{name}"
        if path in self._replies:
            return self._method(path)
        if not any(known.startswith(f"{path}.") for known in self._replies):
            raise AttributeError(path)
        child = InMemoryAnthropicClient(self._replies, prefix=f"{path}.")
        child.calls = child._root_calls = self._root_calls
        return child

    def _method(self, path: str) -> Any:
        def call(**kwargs: Any) -> Any:
            self._root_calls.append((path, kwargs))
            reply = self._replies[path]
            if isinstance(reply, BaseException):
                raise reply
            return reply

        return call


class RecordingApiGateway:
    """The gateway the generated Click commands print through."""

    def __init__(self, text: str = "ok", *, failure: Exception | None = None) -> None:
        self.text = text
        self.failure = failure
        self.printed: list[tuple[str, dict[str, Any]]] = []

    def invoke_and_print(self, method_path: str, **options: Any) -> str:
        self.printed.append((method_path, options))
        if self.failure is not None:
            raise self.failure
        return self.text
