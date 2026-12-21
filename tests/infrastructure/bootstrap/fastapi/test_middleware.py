# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.fastapi_middleware``."""

from __future__ import annotations

import pytest

fastapi = pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher
from vibey.infrastructure.bootstrap.services.fastapi_middleware import FastapiMiddleware


@pytest.fixture
def sender_calls() -> list[tuple[list[str], str, str]]:
    received: list[tuple[list[str], str, str]] = []

    def sender(recipients: list[str], subject: str, body: str) -> None:
        received.append((recipients, subject, body))

    Dispatcher.reset_state()
    Dispatcher.register_dispatcher(sender, recipients=["ops@example.com"])
    yield received
    Dispatcher.reset_state()


def _make_app() -> FastAPI:
    app = FastAPI()
    FastapiMiddleware.install_middleware(app)

    @app.get("/health/live")
    def live() -> dict:
        return {"status": "ok"}

    @app.get("/api/work")
    def work() -> dict:
        return {"ok": True}

    @app.get("/api/boom")
    def boom() -> dict:
        raise HTTPException(status_code=500, detail="oh no")

    @app.get("/api/crash")
    def crash() -> dict:
        raise RuntimeError("explosion")

    return app


def test_middleware_skips_probes(
    sender_calls: list[tuple[list[str], str, str]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = _make_app()
    client = TestClient(app)
    with caplog.at_level(
        "DEBUG", logger="vibey.infrastructure.bootstrap.services.fastapi_middleware"
    ):
        r = client.get("/health/live")
    assert r.status_code == 200
    assert not any("→ HTTP" in record.message for record in caplog.records)


def test_middleware_fires_alert_on_5xx(
    sender_calls: list[tuple[list[str], str, str]],
) -> None:
    app = _make_app()
    client = TestClient(app)
    r = client.get("/api/boom")
    assert r.status_code == 500
    pending = Dispatcher.drain_pending_alerts()
    matched = [p for p in pending if "http_5xx" in p.dedup_key]
    assert matched


def test_middleware_fires_alert_on_uncaught(
    sender_calls: list[tuple[list[str], str, str]],
) -> None:
    app = _make_app()
    client = TestClient(app, raise_server_exceptions=False)
    client.get("/api/crash")
    pending = Dispatcher.drain_pending_alerts()
    matched = [p for p in pending if "http_crash" in p.dedup_key]
    assert matched


def test_alerts_stay_quiet_when_declined_for_both_5xx_and_uncaught(
    sender_calls: list[tuple[list[str], str, str]],
) -> None:
    app = FastAPI()
    FastapiMiddleware.install_middleware(app, fire_alerts=False)

    @app.get("/api/boom")
    def boom() -> dict:
        raise HTTPException(status_code=500, detail="oh no")

    @app.get("/api/crash")
    def crash() -> dict:
        raise RuntimeError("explosion")

    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/api/boom").status_code == 500
    assert client.get("/api/crash").status_code == 500
    assert Dispatcher.drain_pending_alerts() == []
    assert sender_calls == []
