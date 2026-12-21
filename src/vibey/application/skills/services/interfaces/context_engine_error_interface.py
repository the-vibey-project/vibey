# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `ContextEngineError` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ContextEngineErrorInterface(Protocol):
    @staticmethod
    def canonical_json(value: Any) -> str: ...

    @staticmethod
    def sha256(value: str | bytes) -> str: ...

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Stable zero-dependency approximation: UTF-8 characters divided by four."""
        ...

    @staticmethod
    def redact_secrets(text: str) -> str:
        """Remove common labelled and provider-shaped secrets from persisted query data."""
        ...

    @staticmethod
    def build_manifest(root: Path | None = ...) -> dict[str, Any]: ...

    @staticmethod
    def build_index(output: Path, root: Path | None = ...) -> dict[str, Any]: ...

    @staticmethod
    def inspect_index(index_dir: Path) -> dict[str, Any]: ...

    @staticmethod
    def validate_request(
        request: dict[str, Any], *, budget: int | None = ...
    ) -> dict[str, Any]: ...

    @staticmethod
    def search(
        index_dir: Path, request: dict[str, Any] | str, *, limit: int = ...
    ) -> list[dict[str, Any]]: ...

    @staticmethod
    def compile_packet(
        index_dir: Path, raw_request: dict[str, Any], *, budget: int | None = ...
    ) -> tuple[str, dict[str, Any]]: ...

    @staticmethod
    def evaluate(index_dir: Path, cases_path: Path, *, top_k: int = ...) -> dict[str, Any]:
        """Evaluate replayable retrieval cases without persisting task or repository text."""
        ...
