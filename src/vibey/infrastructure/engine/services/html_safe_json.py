# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json

from vibey.infrastructure.engine.services.interfaces.html_safe_json_interface import (
    HtmlSafeJsonInterface,
)


class HtmlSafeJson(HtmlSafeJsonInterface):
    """JSON for serving: the same document always encodes to the same text, and
    nothing in it can end a `<script>` element or open a tag when inlined."""

    def __init__(self, *, indent: int | None = 2) -> None:
        self._indent = indent

    def dumps(self, document: object) -> str:
        text = json.dumps(
            document, sort_keys=True, indent=self._indent, ensure_ascii=True, allow_nan=False
        )
        # JSON syntax has no <, > or &, so each one here is inside a string, where a
        # \u escape means the same character to every JSON reader.
        return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026") + "\n"
