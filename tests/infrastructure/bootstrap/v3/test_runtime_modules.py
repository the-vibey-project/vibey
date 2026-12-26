# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Exhaustive runtime module tests for v3."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

import pytest

pytest.importorskip("sqlalchemy")

from tests.fakes.bootstrap_clients import InMemoryQueueClient, RecordingSqlSession
from vibey.infrastructure.bootstrap.controllers.common import Common
from vibey.infrastructure.bootstrap.controllers.http import Http
from vibey.infrastructure.bootstrap.controllers.multi_queue_router import MultiQueueRouter
from vibey.infrastructure.bootstrap.repositories.db import Db
from vibey.infrastructure.bootstrap.repositories.outbox import Outbox
from vibey.infrastructure.bootstrap.repositories.token_cache import TokenCache
from vibey.infrastructure.bootstrap.services.aks import Aks
from vibey.infrastructure.bootstrap.services.async_ext import AsyncExt
from vibey.infrastructure.bootstrap.services.audit import Audit
from vibey.infrastructure.bootstrap.services.audit_chain import AuditChain
from vibey.infrastructure.bootstrap.services.budget_guard import BudgetGuard
from vibey.infrastructure.bootstrap.services.hmac import Hmac
from vibey.infrastructure.bootstrap.services.identity import Identity
from vibey.infrastructure.bootstrap.services.leader_election import LeaderElection
from vibey.infrastructure.bootstrap.services.multi_unit_limiter import MultiUnitLimiter as RLMU
from vibey.infrastructure.bootstrap.services.replay_guard import ReplayGuard

# --- identity ---


def test_build_tenant_credential_requires_client_id(monkeypatch) -> None:
    monkeypatch.delenv("AZURE_CLIENT_ID", raising=False)
    with pytest.raises(ValueError):
        Identity.build_tenant_credential("tenant-1")


def test_build_tenant_credential_success(monkeypatch) -> None:
    identity = pytest.importorskip("azure.identity")
    monkeypatch.setenv("AZURE_CLIENT_ID", "app-id")
    cred = Identity.build_tenant_credential("tenant-1")
    assert isinstance(cred, identity.WorkloadIdentityCredential)


def test_build_tenant_credential_cached_hit(monkeypatch) -> None:
    TokenCache.invalidate()
    TokenCache.cache_token("t1", "scope", "cached-tok", expires_at=time.time() + 3600)
    result = Identity.build_tenant_credential_cached("t1", "scope", app_client_id="app")
    assert result == "cached-tok"


class _AccessToken:
    def __init__(self) -> None:
        self.token = "fresh"
        self.expires_on = time.time() + 3600


class _Credential:
    def get_token(self, scope: str) -> _AccessToken:
        return _AccessToken()


def test_build_tenant_credential_cached_miss() -> None:
    TokenCache.invalidate()
    result = Identity.build_tenant_credential_cached(
        "t2", "scope", credential_builder=lambda *args, **kwargs: _Credential()
    )
    assert result == "fresh"


def test_token_cache_eviction(monkeypatch) -> None:
    TokenCache.invalidate()
    monkeypatch.setenv("TOKEN_CACHE_MAX_SIZE", "2")
    now = time.time() + 3600
    TokenCache.cache_token("a", "s", "1", now)
    TokenCache.cache_token("b", "s", "2", now)
    TokenCache.cache_token("c", "s", "3", now)
    assert TokenCache.get_cached_token("a", "s") is None


def test_reset_token_cache() -> None:
    TokenCache.cache_token("x", "s", "t", time.time() + 60)
    Identity._reset_token_cache()
    assert TokenCache.get_cached_token("x", "s") is None


# --- db ---


def test_get_db_closes_session(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    Db._reset_db()
    gen = Db.get_db()
    session = next(gen)
    assert session is not None
    gen.close()
    Db._reset_db()


def test_get_engine_singleton(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    Db._reset_db()
    e1 = Db.get_engine()
    e2 = Db.get_engine()
    assert e1 is e2
    Db._reset_db()


# --- outbox ---


def test_outbox_claim_and_mark_sent() -> None:
    session = RecordingSqlSession()
    outbox = Outbox(session)
    outbox.enqueue(idempotency_key="k", payload={"a": 1})
    assert outbox.claim("fake-id") is True
    outbox.mark_sent("fake-id")
    assert len(session.executed) == 3


def test_outbox_mark_failed_caps_attempts() -> None:
    session = RecordingSqlSession()
    Outbox(session).mark_failed("id", "err", max_attempts=3)
    ((_, params),) = session.executed
    assert params["max"] == 3


def test_drain_outbox_claim_miss() -> None:
    session = RecordingSqlSession(rows=[("id-1", '{"x": 1}')], rowcount=0)

    count = Outbox.drain_outbox(session, lambda p: None)
    assert count == 0


# --- auth / audit / governance ---


def test_hmac_sha256_prefix_variants() -> None:
    import hashlib
    import hmac

    body = b"payload"
    secret = "sec"
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert Hmac.verify_hmac_signature(secret, body, f"sha256={digest}")
    assert Hmac.verify_hmac_signature(secret, body, digest)


def test_hmac_rejects_empty() -> None:
    assert Hmac.verify_hmac_signature("", b"x", "sha256=abc") is False


def test_verify_chain_single_record() -> None:
    stored: list = []

    chain = AuditChain(storage_fn=stored.append)
    r = chain.append_chained("LOGIN", actor="a", resource="/")
    assert Audit.verify_chain([r]) is True


def test_budget_guard_commit_and_check() -> None:
    guard = BudgetGuard()
    guard.set_budget("p", "month", 100.0)
    guard.commit("p", "month", 40.0)
    check = guard.check("p", "month", 50.0)
    assert check.allowed is True
    check2 = guard.check("p", "month", 70.0)
    assert check2.allowed is False


def test_multi_unit_fail_closed() -> None:
    lim = RLMU(limits={"pages": (1.0, 0.1)}, fail_closed=True)
    assert lim.allow("pages") is True
    assert lim.allow("pages") is False
    assert lim.allow("unknown_unit") is False


# --- http ---


def test_normalize_pem_crlf_and_spaces() -> None:
    pem = "-----BEGIN CERT----- line -----END CERT-----"
    out = Http.normalize_pem(pem)
    assert "BEGIN CERT" in out


def test_write_temp_pem_creates_file() -> None:
    path = Http.write_temp_pem("-----BEGIN\\nX\\n-----END")
    assert Path(path).exists()
    Path(path).unlink()


def test_request_with_retry_ssrf_blocked() -> None:
    with pytest.raises(ValueError):
        Http.request_with_retry("GET", "http://169.254.169.254/")


def test_inject_traceparent_with_correlation(monkeypatch) -> None:
    from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter

    CorrelationFilter.set_correlation_id("abc-def-ghi")
    hdrs = Common.inject_traceparent({})
    assert "traceparent" in hdrs


# --- aks / servicebus ---


def test_build_info_all_keys(monkeypatch) -> None:
    monkeypatch.setenv("BUILD_VERSION", "3.0.0")
    monkeypatch.setenv("GIT_SHA", "abc")
    info = Aks.build_info()
    assert info["version"] == "3.0.0"
    assert info["git_sha"] == "abc"


def test_async_sigterm_handler() -> None:
    async def _run() -> None:
        stop = Aks.setup_async_sigterm_handler()
        assert isinstance(stop, asyncio.Event)

    asyncio.run(_run())


def test_leader_election_with_holder(monkeypatch) -> None:
    monkeypatch.setenv("LEADER_ELECTION_CONFIGMAP", "lock")
    monkeypatch.setenv("LEADER_HOLDER", "other-pod")
    le = LeaderElection()
    le.start()
    assert le.is_leader is False
    le.stop()


def test_replay_guard_ttl_eviction() -> None:
    guard = ReplayGuard(max_size=10, ttl_seconds=0.001)
    assert guard.seen("k") is False
    time.sleep(0.002)
    assert guard.seen("k") is False


def test_service_bus_transport_type_ws(monkeypatch) -> None:
    monkeypatch.setenv("SERVICE_BUS_TRANSPORT_TYPE", "websocket")
    assert AsyncExt.service_bus_transport_type() == "websocket"


def test_multi_queue_router_send() -> None:
    pytest.importorskip("azure.servicebus")
    client = InMemoryQueueClient()
    MultiQueueRouter(client).send("q1", b"hello")
    assert len(client.senders["q1"].sent) == 1
