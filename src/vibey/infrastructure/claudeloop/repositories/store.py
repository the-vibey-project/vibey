# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from vibey.infrastructure.claudeloop.repositories.interfaces.store_interface import StoreInterface


class Store(StoreInterface):
    """Run-scoped resource store under `.claudeloop/runs/<id>/resources/`."""

    @staticmethod
    def _safe_name(name: str) -> str:
        cleaned = "".join(c if c.isalnum() or c in "-_." else "_" for c in name.strip())
        if not cleaned:
            raise ValueError("name must not be blank")
        return cleaned

    @staticmethod
    def _read_json_list(path: Path) -> list[str]:
        if not path.is_file():
            return []
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(x) for x in data]
        return []

    @staticmethod
    def _read_json_dict(path: Path) -> dict[str, Any]:
        if not path.is_file():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return dict(data)
        return {}

    @staticmethod
    def _append_unique_json_list(path: Path, value: str) -> None:
        items = Store._read_json_list(path)
        if value not in items:
            items.append(value)
            path.write_text(json.dumps(items, indent=2) + "\n", encoding="utf-8")

    @staticmethod
    def _remove_from_json_list(path: Path, value: str) -> None:
        items = [x for x in Store._read_json_list(path) if x != value]
        path.write_text(json.dumps(items, indent=2) + "\n", encoding="utf-8")
