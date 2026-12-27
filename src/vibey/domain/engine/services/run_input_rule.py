# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import hashlib
import json
from typing import cast

from vibey.domain.engine.services.interfaces.run_input_rule_interface import RunInputRuleInterface
from vibey.domain.engine.services.run_input import RunInput


class RunInputRule(RunInputRuleInterface):
    """Declared by `interfaces/run_input_interface.py::RunInputRuleInterface`."""

    def digest_of(self, data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def valid_name(self, name: str, *, max_bytes: int = RunInput.NAME_MAX_BYTES) -> str | None:
        if not name:
            return "is empty"
        if name in {".", ".."}:
            return f"{name!r} names a folder, not a file"
        if "/" in name or "\\" in name:
            return "contains a path separator"
        if "\x00" in name:
            return "contains a NUL"
        try:
            size = len(name.encode("utf-8"))
        except UnicodeEncodeError:
            return "is not text that can be written as UTF-8"
        if size > max_bytes:
            return f"is {size} bytes long; at most {max_bytes} are allowed"
        return None

    def is_digest(self, text: str) -> bool:
        return RunInput._DIGEST.fullmatch(text) is not None

    def name_digest(self, name: str) -> str:
        return hashlib.sha256(name.encode("utf-8", errors="surrogatepass")).hexdigest()

    def row_of(self, line: bytes) -> RunInput | None:
        try:
            row = json.loads(line)
        except ValueError:  # not JSON, or not UTF-8
            return None
        if not isinstance(row, dict):
            return None
        digest, kind, name, size = (row.get(key) for key in ("digest", "kind", "name", "size"))
        if not (isinstance(digest, str) and self.is_digest(digest)):
            return None
        if kind not in RunInput.INPUT_KINDS or not isinstance(name, str):
            return None
        if self.valid_name(name) is not None:
            return None  # an index is data a person or a bucket's writer can edit: check names
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            return None
        return RunInput(digest=digest, kind=cast(RunInput.InputKind, kind), name=name, size=size)
