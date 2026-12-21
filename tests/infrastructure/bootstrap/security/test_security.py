# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.security``."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from vibey.infrastructure.bootstrap.services.security import Security


class TestCompareSecrets:
    def test_match(self) -> None:
        assert Security.compare_secrets("abc", "abc") is True

    def test_mismatch(self) -> None:
        assert Security.compare_secrets("abc", "xyz") is False

    def test_none_left(self) -> None:
        assert Security.compare_secrets(None, "abc") is False

    def test_none_right(self) -> None:
        assert Security.compare_secrets("abc", None) is False

    def test_both_none(self) -> None:
        assert Security.compare_secrets(None, None) is False

    def test_empty(self) -> None:
        assert Security.compare_secrets("", "abc") is False
        assert Security.compare_secrets("abc", "") is False

    def test_bytes_input(self) -> None:
        assert Security.compare_secrets(b"abc", b"abc") is True
        assert Security.compare_secrets("abc", b"abc") is True

    def test_uses_compare_digest(self) -> None:
        source = (
            Path(__file__).resolve().parents[4]
            / "src"
            / "vibey"
            / "infrastructure"
            / "bootstrap"
            / "security"
            / "__init__.py"
        )
        text = source.read_text()
        assert "hmac.compare_digest" in text, "compare_secrets must use hmac.compare_digest, not =="


class TestVerifyApiKeyHeader:
    def test_fail_open_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("API_KEY", raising=False)
        # Should not raise
        asyncio.run(Security.verify_api_key_header(None))
        asyncio.run(Security.verify_api_key_header("anything"))

    def test_strict_mode_raises_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        pytest.importorskip("fastapi")
        from fastapi import HTTPException

        monkeypatch.delenv("API_KEY", raising=False)
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(Security.verify_api_key_header(None, fail_open_when_unset=False))
        assert exc_info.value.status_code == 401

    def test_mismatch_raises_401(self, monkeypatch: pytest.MonkeyPatch) -> None:
        pytest.importorskip("fastapi")
        from fastapi import HTTPException

        monkeypatch.setenv("API_KEY", "expected")
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(Security.verify_api_key_header("wrong"))
        assert exc_info.value.status_code == 401

    def test_match_passes(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("API_KEY", "expected")
        # Should not raise:
        asyncio.run(Security.verify_api_key_header("expected"))
