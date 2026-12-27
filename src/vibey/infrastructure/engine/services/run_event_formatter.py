# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.infrastructure.engine.services.interfaces.run_event_formatter_interface import (
    RunEventFormatterInterface,
)
from vibey.infrastructure.engine.services.wire_log_reader import WireLogReader


class RunEventFormatter(RunEventFormatterInterface):
    """Turns one engine session's events into text: what the model asked for, what came back,
    what it said and how long each turn took.

    The model's answer arrives as many `text_delta` fragments; like `WireFormatter`, this
    appends them where the last one ended so the answer grows on one line of output, and any
    other event first closes that line. It holds that one fact (is an answer open) and nothing
    else."""

    def __init__(self, *, max_chars: int | None = None) -> None:
        self._max = max_chars
        self._streaming = False

    def close(self) -> str:
        """The newline that ends an answer left open, when output moves to another stream."""
        closing = "\n" if self._streaming else ""
        self._streaming = False
        return closing

    def render(self, event: Mapping[str, object]) -> str:
        kind = str(event.get("type") or event.get("event_type") or event.get("kind") or "event")
        if kind == "text_delta":
            opening = "" if self._streaming else "  answer: "
            self._streaming = True
            return opening + str(event.get("text", ""))
        closing = "\n" if self._streaming else ""
        self._streaming = False
        return closing + self._line(kind, event) + "\n"

    def _line(self, kind: str, event: Mapping[str, object]) -> str:
        limit = self._max or WireLogReader._ARGUMENT_LIMIT
        if kind == "reasoning":
            text = str(event.get("text", ""))
            shown = text if self._max is None else text[: self._max]
            return "  thinking: " + shown.strip().replace("\n", "\n    ")
        if kind == "tool.call":
            return (
                f"  turn {event.get('turn')} -> {event.get('name')} "
                f"{WireLogReader._brief(event.get('arguments', {}), limit)}"
            )
        if kind == "tool_result":
            return f"    <- {event.get('name')}: {self._result(event.get('result'))}"
        if kind == "turn.completed":
            return (
                f"  turn {event.get('turn')} done - {WireLogReader._seconds(event.get('duration_ms'))}"
                f" (model {WireLogReader._seconds(event.get('model_ms'))})"
                f" - in {event.get('input_tokens')} tokens - out {event.get('output_tokens')} tokens"
            )
        if kind == "failed":
            return (
                f"  !!! failed: {event.get('reason')} (turn {event.get('turn')} of "
                f"{event.get('max_turns')})"
            )
        if kind == "prompt.received":
            return f"  >>> prompt: {WireLogReader._brief(event.get('text', ''), limit)}"
        return f"  {kind} {WireLogReader._brief({k: v for k, v in event.items() if k != 'type'}, limit)}"

    def _result(self, result: object) -> str:
        limit = self._max or WireLogReader._RESULT_LIMIT
        if not isinstance(result, Mapping):
            return WireLogReader._brief(result, limit)
        if "error" in result:
            return f"error: {WireLogReader._brief(result['error'], limit)}"
        if "exit_code" in result:
            output = str(result.get("output", "")).strip()
            tail = WireLogReader._brief(output[-limit:], limit) if output else ""
            return f"exit {result['exit_code']}" + (f" - {tail}" if tail else "")
        if "matches" in result or "files" in result:
            found = result.get("count", len(result.get("matches") or result.get("files") or []))
            return f"{found} found"
        if "content" in result:
            return f"{len(str(result['content']))} characters"
        if "written" in result:
            return f"wrote {result['written']} characters"
        return WireLogReader._brief(dict(result), limit)
