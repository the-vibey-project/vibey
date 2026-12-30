# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A model's JSON reply, as a loop hands it over.

A loop asks its session to end with a done marker on its own line, followed by a verdict
object. A reply that was asked for JSON therefore arrives as the JSON and then that block.
The JSON is decoded first and only what is left over is examined, so a marker inside a JSON
string is part of the string and never cuts it.
"""

from __future__ import annotations

import json

from vibey.domain.engine.services.interfaces.model_reply_interface import ModelReplyInterface


class ModelReply(ModelReplyInterface):
    """Reads the reply of a loop whose done marker is `done_marker`."""

    _FENCE = "```json"
    _NOT_JSON = "provider did not return valid JSON"

    def __init__(self, done_marker: str) -> None:
        self._marker = done_marker

    def object(self, text: str) -> dict[str, object]:
        """The one JSON object in `text`. Bare, it may be followed only by the done marker
        block; in a ```json fence, the closing fence ends it. Else a `ValueError`."""
        body = text.strip()
        fence = -1 if body.startswith(("{", "[")) else body.find(ModelReply._FENCE)
        if fence >= 0:
            body = body[fence + len(ModelReply._FENCE) :].lstrip()
        try:
            value, end = json.JSONDecoder().raw_decode(body)
        except json.JSONDecodeError as exc:
            if fence >= 0 and "```" not in body:
                raise ValueError("provider JSON fence is not closed") from exc
            raise ValueError(f"{ModelReply._NOT_JSON}: {exc.msg}") from exc
        rest = body[end:].strip()
        if fence >= 0:
            # A closing fence ends the answer, so commentary after it is not part of it.
            # A marker block may also sit inside the fence, before it closes.
            if rest.startswith("```"):
                rest = ""
            elif "```" not in rest:
                raise ValueError("provider JSON fence is not closed")
        if rest and not self._marked(rest):
            raise ValueError(f"{ModelReply._NOT_JSON}: there is other text after it")
        if not isinstance(value, dict):
            raise ValueError("provider JSON must be an object")
        return value

    def _marked(self, rest: str) -> bool:
        """True when `rest` begins with the marker as a whole line of its own."""
        first, _, _ = rest.partition("\n")
        return first.strip() == self._marker
