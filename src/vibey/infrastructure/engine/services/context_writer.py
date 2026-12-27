# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.context_writer_interface import (
    ContextWriterInterface,
)


class ContextWriter(ContextWriterInterface):
    """Filesystem adapter for accepted DESIGN artifacts."""

    @staticmethod
    def write_context_artifacts(repo_path: Path, artifacts: Mapping[str, str]) -> tuple[Path, ...]:
        context_dir = repo_path / ".vibey" / "context"
        context_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []
        for name, content in artifacts.items():
            if Path(name).name != name:
                raise ValueError(f"artifact name must be a filename, got {name!r}")
            path = context_dir / name
            if path.exists() and path.read_text() == content:
                continue
            path.write_text(content)
            written.append(path)
        return tuple(written)
