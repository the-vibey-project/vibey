# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from typing import Any

from vibey.infrastructure.gh.services.interfaces.paginated_json_interface import (
    PaginatedJsonInterface,
)


class PaginatedJson(PaginatedJsonInterface):
    """Implements `PaginatedJsonInterface`."""

    @staticmethod
    def decode(text: str) -> list[dict[str, Any]]:
        decoder = json.JSONDecoder()
        items: list[dict[str, Any]] = []
        index = 0
        while True:
            while index < len(text) and text[index].isspace():
                index += 1
            if index == len(text):
                return items
            page, index = decoder.raw_decode(text, index)
            if not isinstance(page, list):
                raise TypeError("a paginated listing must be a JSON array")
            items.extend(item for item in page if isinstance(item, dict))
