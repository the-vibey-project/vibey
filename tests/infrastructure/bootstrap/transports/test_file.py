# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""File transport tests."""

from __future__ import annotations

import logging
from pathlib import Path

from vibey.infrastructure.bootstrap.controllers._counting_file_handler import _CountingFileHandler


def test_make_file_handler_writes_json(tmp_path: Path, monkeypatch) -> None:
    log_path = tmp_path / "app.jsonl"
    monkeypatch.setenv("FILE_LOG_PATH", str(log_path))
    handler = _CountingFileHandler.make_file_handler()
    assert handler is not None
    try:
        rec = logging.LogRecord("svc", logging.INFO, __file__, 1, "hello", None, None)
        handler.emit(rec)
        handler.flush()
    finally:
        handler.close()
    assert log_path.exists()
    assert "hello" in log_path.read_text()


def test_make_file_handler_returns_none_without_path(monkeypatch) -> None:
    monkeypatch.delenv("FILE_LOG_PATH", raising=False)
    assert _CountingFileHandler.make_file_handler() is None
