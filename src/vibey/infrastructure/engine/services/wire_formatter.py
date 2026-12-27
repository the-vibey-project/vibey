# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping

from vibey.infrastructure.engine.services.interfaces.wire_formatter_interface import (
    WireFormatterInterface,
)
from vibey.infrastructure.engine.services.wire_log_reader import WireLogReader


class WireFormatter(WireFormatterInterface):
    """Turns records into text, one `render` at a time.

    Streamed text is appended where the last piece ended, so the answer grows on one line
    of output the way it does in the model; anything else first closes that line. The
    formatter holds that one fact (which stream is open) and nothing else."""

    def __init__(self, *, max_chars: int | None = None) -> None:
        self._max_chars = max_chars
        self._open: tuple[str, int, str] | None = None
        self._streamed: set[tuple[str, int]] = set()

    def close(self) -> str:
        """The newline that ends an answer left open, when output moves to another stream."""
        closing = "\n" if self._open is not None else ""
        self._open = None
        return closing

    def render(self, record: Mapping[str, object]) -> str:
        kind = record.get("kind")
        if kind == "chunk":
            return self._chunk(record)
        closing = "\n" if self._open is not None else ""
        self._open = None
        if kind == "request":
            return closing + self._request(record)
        if kind == "response":
            return closing + self._response(record)
        if kind == "error":
            return closing + self._error(record)
        if kind == "session":
            return closing + self._session(record)
        return closing + json.dumps(record, ensure_ascii=False) + "\n"

    @staticmethod
    def _session(record: Mapping[str, object]) -> str:
        """The banner above an engine session's events: which engine, which work item."""
        item = record.get("work_item")
        where = f" - work item {item}" if item else ""
        run = str(record.get("run_id") or "")[:8]
        return f"[{WireLogReader._clock(record)}] === {record.get('engine')} session{where} - run {run} ===\n"

    def _label(self, record: Mapping[str, object]) -> str:
        return f"{record.get('call')} attempt {record.get('attempt')}"

    def _text(self, text: str, indent: str = "    ") -> str:
        extra = ""
        if self._max_chars is not None and len(text) > self._max_chars:
            extra = f"\n{indent}... [{len(text) - self._max_chars} more characters]"
            text = text[: self._max_chars]
        return "".join(f"{indent}{line}\n" for line in text.splitlines() or [""]) + (
            extra + "\n" if extra else ""
        )

    def _request(self, record: Mapping[str, object]) -> str:
        payload = record.get("payload")
        payload = payload if isinstance(payload, dict) else {}
        options = payload.get("options")
        options = options if isinstance(options, dict) else {}
        form = payload.get("format")
        shape = "json" if form == "json" else "schema" if isinstance(form, dict) else "free text"
        head = (
            f"[{WireLogReader._clock(record)}] >>> request {self._label(record)} - {payload.get('model')}"
            f" - num_ctx {options.get('num_ctx')} - num_predict {options.get('num_predict')}"
            f" - answer as {shape}\n"
        )
        messages = payload.get("messages")
        body = ""
        for message in messages if isinstance(messages, list) else []:
            if isinstance(message, dict):
                body += f"  {message.get('role')}:\n{self._text(str(message.get('content')))}"
        return head + body

    def _chunk(self, record: Mapping[str, object]) -> str:
        call, attempt = str(record.get("call")), record.get("attempt")
        out = ""
        for field, label in (("thinking", "thinking"), ("content", "answer")):
            text = record.get(field)
            if not isinstance(text, str) or not text:
                continue
            key = (call, attempt if isinstance(attempt, int) else 0, field)
            if self._open != key:
                out += ("\n" if self._open is not None else "") + f"  {label}: "
                self._open = key
            self._streamed.add(key[:2])
            out += text
        return out

    def _response(self, record: Mapping[str, object]) -> str:
        body = record.get("body")
        body = body if isinstance(body, dict) else {}
        facts = [f"{WireLogReader._number(record.get('elapsed_s')) or 0:.1f}s"]
        prompt, output = (
            WireLogReader._number(body.get("prompt_eval_count")),
            WireLogReader._number(body.get("eval_count")),
        )
        if prompt is not None:
            facts.append(f"prompt {prompt:.0f} tokens")
        if output is not None:
            facts.append(f"output {output:.0f} tokens")
        duration = WireLogReader._number(body.get("eval_duration"))
        if output is not None and duration:
            facts.append(f"{output / (duration / 1e9):.1f} tokens/s")
        if body.get("done_reason"):
            facts.append(f"stopped: {body['done_reason']}")
        # Where the time went besides generating: a model reloaded from disk (`load`) or a long
        # prompt read (`prompt eval`) can cost minutes the token rate never shows.
        for key, label in (("load_duration", "load"), ("prompt_eval_duration", "prompt eval")):
            nanoseconds = WireLogReader._number(body.get(key))
            if nanoseconds is not None:
                facts.append(f"{label} {nanoseconds / 1e9:.1f}s")
        out = (
            f"[{WireLogReader._clock(record)}] <<< response {self._label(record)} - "
            + " - ".join(facts)
            + "\n"
        )
        attempt = record.get("attempt")
        shown = (str(record.get("call")), attempt if isinstance(attempt, int) else 0)
        message = body.get("message")
        said = message.get("content") if isinstance(message, dict) else None
        if shown not in self._streamed and isinstance(said, str) and said:
            out += "  answer:\n" + self._text(said)
        return out

    def _error(self, record: Mapping[str, object]) -> str:
        return (
            f"[{WireLogReader._clock(record)}] !!! error {self._label(record)} - "
            f"{WireLogReader._number(record.get('elapsed_s')) or 0:.1f}s - "
            f"{record.get('error_type')}: {record.get('error')}\n"
        )
