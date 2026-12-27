# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Panther, ADX and Event Hubs: lazy client construction and the failure paths.

The three cloud shippers all build their SDK client on first use rather than at
construction, so a missing credential or an unreachable endpoint costs a dropped batch
instead of a failed start-up. These tests pin that down without touching a network.
"""

from __future__ import annotations

import gzip
import json
import logging

import pytest

from tests.fakes.bootstrap_transports import (
    InMemoryEventHub,
    InMemoryKustoIngest,
    RecordingHttpSession,
)
from vibey.infrastructure.bootstrap.controllers.adx_handler import AdxHandler
from vibey.infrastructure.bootstrap.controllers.event_hubs_handler import EventHubsHandler
from vibey.infrastructure.bootstrap.controllers.panther_handler import PantherHandler
from vibey.infrastructure.bootstrap.repositories.event_hub_producer_factory import (
    EventHubProducerFactory,
)
from vibey.infrastructure.bootstrap.repositories.http_session_factory import HttpSessionFactory
from vibey.infrastructure.bootstrap.repositories.kusto_ingest_client_factory import (
    KustoIngestClientFactory,
)
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.panther import Panther
from vibey.infrastructure.bootstrap.services.panther_search_client import PantherSearchClient


def record(msg: str = "hi") -> logging.LogRecord:
    return logging.LogRecord("svc", logging.INFO, __file__, 1, msg, None, None)


class Credential:
    """The duck type the Azure SDKs require; never actually asked for a token here."""

    def get_token(self, *scopes, **kw):  # pragma: no cover - no request is made
        raise AssertionError("no token is fetched in these tests")

    def close(self) -> None:  # pragma: no cover - not always called
        pass


# ═══════════════════════════════════════════════════════════════ Panther


class RaisingFormatter(logging.Formatter):
    def format(self, record):
        raise RuntimeError("formatter died")


class CredentialBuilder:
    def __init__(self) -> None:
        self.built = Credential()
        self.calls = 0

    def __call__(self) -> Credential:
        self.calls += 1
        return self.built


def panther_handler(session: RecordingHttpSession, **kw) -> PantherHandler:
    return PantherHandler(
        api_host="https://panther.example.com/",
        log_source_id="src",
        log_source_token="tok",
        flush_interval=3600.0,
        session_factory=session,
        **kw,
    )


@pytest.fixture
def panther():
    session = RecordingHttpSession()
    h = panther_handler(session, batch_size=1000)
    try:
        yield h, session
    finally:
        h.close()


def test_the_trailing_slash_is_not_doubled_into_the_endpoint(panther):
    h, _ = panther
    assert h._endpoint == "https://panther.example.com/logsources/src/events"


def test_a_record_that_is_not_json_is_shipped_as_a_message(panther):
    h, _ = panther
    h.setFormatter(logging.Formatter("%(message)s"))
    h.emit(record("plain text, not json"))
    assert json.loads(h._buffer[0]) == {"message": "plain text, not json"}


def test_a_full_batch_wakes_the_shipper(panther):
    h, _ = panther
    h._batch_size = 2
    h._flush_now.clear()
    h.emit(record("a"))
    assert not h._flush_now.is_set()
    h.emit(record("b"))
    assert h._flush_now.is_set()


def test_a_record_that_cannot_be_formatted_is_handled(panther, capsys):
    h, _ = panther
    h.setFormatter(RaisingFormatter())
    h.emit(record())
    assert "formatter died" in capsys.readouterr().err
    assert not h._buffer


def test_close_survives_a_session_that_refuses_to_close():
    session = RecordingHttpSession(close_error=RuntimeError("socket already gone"))
    h = panther_handler(session)
    h.close()  # must not raise
    assert session.closed == 1


def test_a_buffered_line_that_is_not_json_still_ships_as_an_event(panther):
    h, session = panther
    assert h._ship(["{not json"]).count == 1
    sent = json.loads(session.posts[-1].data)
    assert sent["events"] == [{"message": "{not json"}]


def test_shipping_nothing_makes_no_request(panther):
    h, session = panther
    assert h._ship([]).count == 0
    assert session.posts == []


def test_a_payload_over_the_threshold_is_gzipped(panther):
    h, session = panther
    h.gzip_threshold = 10
    h._ship([json.dumps({"m": "x" * 100})])

    sent = session.posts[-1]
    assert sent.headers["Content-Encoding"] == "gzip"
    assert json.loads(gzip.decompress(sent.data))["events"][0]["m"] == "x" * 100


class TestPantherSearch:
    def client(self, session: RecordingHttpSession) -> PantherSearchClient:
        return PantherSearchClient(
            api_host="https://panther.example.com/", api_key="k", session_factory=session
        )

    def test_a_successful_search_returns_its_events(self):
        session = RecordingHttpSession(body={"data": {"search": {"events": [{"id": "1"}]}}})
        assert self.client(session).search("field = 'x'", limit=5) == [{"id": "1"}]
        assert session.posts[-1].headers["X-API-Key"] == "k"

    def test_a_non_200_yields_no_events_rather_than_an_error(self):
        assert self.client(RecordingHttpSession(403)).search("anything") == []

    def test_a_transport_failure_yields_no_events(self):
        session = RecordingHttpSession(post_error=RuntimeError("connection reset"))
        assert self.client(session).search("anything") == []

    def test_close_survives_a_session_that_refuses_to_close(self):
        session = RecordingHttpSession(close_error=RuntimeError("already closed"))
        assert self.client(session).close() is None  # must not raise

    def test_the_factory_needs_both_a_host_and_a_key(self, monkeypatch):
        assert Panther.make_panther_search_client() is None
        monkeypatch.setenv("PANTHER_API_HOST", "https://panther.example.com")
        assert Panther.make_panther_search_client() is None

    def test_without_requests_there_is_no_search_client(self, monkeypatch):
        monkeypatch.setenv("PANTHER_API_HOST", "https://panther.example.com")
        monkeypatch.setenv("PANTHER_API_KEY", "k")
        session = RecordingHttpSession(construction_error=ImportError("no requests"))
        assert Panther.make_panther_search_client(session_factory=session) is None


# ═══════════════════════════════════════════════════════════════ ADX


def adx_handler(ingest: InMemoryKustoIngest, **kw) -> AdxHandler:
    kw.setdefault("database", "logs")
    return AdxHandler(
        cluster_uri="https://c.kusto.windows.net",
        credential=Credential(),
        flush_interval=3600.0,
        client_factory=ingest,
        **kw,
    )


def test_adx_builds_its_ingest_client_once_from_the_supplied_credential():
    ingest = InMemoryKustoIngest()
    h = adx_handler(ingest)
    try:
        first = h._get_client()
        assert h._get_client() is first  # cached, not rebuilt per flush
        assert ingest.created == [("https://c.kusto.windows.net", h._credential)]
    finally:
        h.close()


@pytest.mark.parametrize("supplied", [None, Credential()])
def test_adx_factory_falls_back_to_the_managed_identity_credential(supplied):
    builder = CredentialBuilder()
    client = KustoIngestClientFactory(credential_builder=builder).create(
        "https://cluster.kusto.windows.net", supplied
    )
    assert hasattr(client, "ingest_from_stream")
    assert builder.calls == (1 if supplied is None else 0)


def test_an_adx_ingest_failure_is_reported_not_raised():
    h = adx_handler(InMemoryKustoIngest(failure=RuntimeError("cluster is throttling")))
    try:
        result = h._ship([json.dumps({"m": 1})])
        assert (result.ok, result.count) == (False, 0)
    finally:
        h.close()


def test_adx_ships_the_batch_as_multijson():
    ingest = InMemoryKustoIngest()
    h = adx_handler(ingest, table="Audit")
    try:
        Counters._reset_counters()
        assert h._ship(['{"m":1}', '{"m":2}']).count == 2
        (sent,) = ingest.ingestions
        assert (sent.database, sent.table) == ("logs", "Audit")
        assert sent.payload == '{"m":1}\n{"m":2}'
        assert Counters.counter_snapshot()["adx.transport.flushes"] == 1
    finally:
        h.close()


class NoKustoAdxHandler(AdxHandler):
    def __init__(self, **kwargs):
        raise ImportError("no azure-kusto")


class TestAdxFactory:
    def test_a_cluster_without_a_database_is_not_enough(self, monkeypatch):
        monkeypatch.setenv("ADX_CLUSTER_URI", "https://c.kusto.windows.net")
        assert AdxHandler.make_adx_handler() is None

    def test_without_the_kusto_extra_the_transport_disables_itself(self, monkeypatch, caplog):
        monkeypatch.setenv("ADX_CLUSTER_URI", "https://c.kusto.windows.net")
        monkeypatch.setenv("ADX_DATABASE", "logs")
        with caplog.at_level(logging.DEBUG):
            assert NoKustoAdxHandler.make_adx_handler() is None
        assert "adxlog" in caplog.text


@pytest.mark.parametrize(
    "resolver, default, raw, expected",
    [
        (AdxHandler._int_env, 200, "junk", 200),
        (AdxHandler._float_env, 5.0, "junk", 5.0),
        (EventHubsHandler._int_env, 100, "junk", 100),
        (EventHubsHandler._float_env, 5.0, "junk", 5.0),
        (Panther._int_env, 500, "junk", 500),
        (Panther._float_env, 5.0, "junk", 5.0),
    ],
)
def test_cloud_env_helpers_fall_back_on_junk(monkeypatch, resolver, default, raw, expected):
    monkeypatch.setenv("X_CLOUD", raw)
    assert resolver("X_CLOUD", default) == expected


# ═══════════════════════════════════════════════════════════ Event Hubs


def event_hubs_handler(hub: InMemoryEventHub) -> EventHubsHandler:
    return EventHubsHandler(
        fully_qualified_namespace="ns.servicebus.windows.net",
        eventhub_name="logs",
        credential=Credential(),
        flush_interval=3600.0,
        client_factory=hub,
    )


def test_event_hubs_builds_its_producer_once_from_the_supplied_credential():
    hub = InMemoryEventHub()
    h = event_hubs_handler(hub)
    try:
        first = h._get_producer()
        assert h._get_producer() is first
        assert hub.created == [("ns.servicebus.windows.net", "logs", h._credential)]
    finally:
        h.close()


@pytest.mark.parametrize("supplied", [None, Credential()])
def test_event_hubs_factory_falls_back_to_the_managed_identity_credential(supplied):
    builder = CredentialBuilder()
    producer = EventHubProducerFactory(credential_builder=builder).create(
        "ns.servicebus.windows.net", "logs", supplied
    )
    assert producer.eventhub_name == "logs"
    assert builder.calls == (1 if supplied is None else 0)


class NoEventHubsHandler(EventHubsHandler):
    def __init__(self, **kwargs):
        raise ImportError("no azure-eventhub")


class TestEventHubsFactory:
    def test_a_namespace_without_a_hub_name_is_not_enough(self, monkeypatch):
        monkeypatch.setenv("EVENTHUB_FQNS", "ns.servicebus.windows.net")
        assert EventHubsHandler.make_event_hubs_handler() is None

    def test_without_the_eventhubs_extra_the_transport_disables_itself(self, monkeypatch, caplog):
        monkeypatch.setenv("EVENTHUB_FQNS", "ns.servicebus.windows.net")
        monkeypatch.setenv("EVENTHUB_NAME", "logs")
        with caplog.at_level(logging.DEBUG):
            assert NoEventHubsHandler.make_event_hubs_handler() is None
        assert "eventhubslog" in caplog.text


def test_adx_ships_nothing_for_an_empty_batch():
    ingest = InMemoryKustoIngest()
    h = adx_handler(ingest)
    try:
        assert h._ship([]).count == 0
        assert ingest.ingestions == []
    finally:
        h.close()


def test_event_hubs_sends_one_batch_per_flush():
    hub = InMemoryEventHub()
    h = event_hubs_handler(hub)
    try:
        Counters._reset_counters()
        assert h._ship(['{"m":1}', '{"m":2}']).count == 2
        assert hub.sent == [[b'{"m":1}', b'{"m":2}']]
        assert Counters.counter_snapshot()["event_hubs.transport.flushes"] == 1
    finally:
        h.close()


def test_a_batch_over_the_event_hubs_size_limit_is_reported_not_raised():
    hub = InMemoryEventHub(max_size_bytes=8)
    h = event_hubs_handler(hub)
    try:
        result = h._ship(['{"m":1}', '{"m":2}'])
        assert (result.ok, result.count, hub.sent) == (False, 0, [])
    finally:
        h.close()


def test_event_hubs_ships_nothing_for_an_empty_batch():
    hub = InMemoryEventHub()
    h = event_hubs_handler(hub)
    try:
        assert h._ship([]).count == 0
        assert hub.sent == []
    finally:
        h.close()


def test_an_event_hubs_send_failure_is_reported_not_raised():
    h = event_hubs_handler(InMemoryEventHub(send_error=RuntimeError("namespace unreachable")))
    try:
        result = h._ship(['{"m":1}'])
        assert (result.ok, result.count) == (False, 0)
    finally:
        h.close()


def test_closing_event_hubs_closes_the_producer_and_survives_it_failing():
    hub = InMemoryEventHub(close_error=RuntimeError("link already detached"))
    h = event_hubs_handler(hub)
    h._get_producer()
    h.close()  # must not raise
    assert hub.closed == 1


def test_closing_event_hubs_that_never_produced_anything_is_a_no_op():
    hub = InMemoryEventHub()
    h = event_hubs_handler(hub)
    h.close()
    assert (hub.created, hub.closed) == ([], 0)


def test_a_panther_post_that_never_completes_is_reported_not_raised(panther):
    h, session = panther
    session.post_error = RuntimeError("connection reset by peer")
    result = h._ship([json.dumps({"m": 1})])
    assert (result.ok, result.count) == (False, 0)


def test_a_throttled_panther_post_is_counted_and_retried_later(panther):
    h, session = panther
    session.status_code = 429
    Counters._reset_counters()
    result = h._ship([json.dumps({"m": 1})])
    assert (result.ok, result.count) == (False, 0)
    assert Counters.counter_snapshot()["panther.transport.throttled"] == 1


def test_the_http_session_retries_the_statuses_that_are_worth_retrying():
    session = HttpSessionFactory().create()
    try:
        adapter = session.get_adapter("https://panther.example.com")
        retry = adapter.max_retries
        assert retry.total == 5
        assert set(retry.status_forcelist) == {408, 429, 500, 502, 503, 504}
        assert retry.allowed_methods == frozenset(["POST"])
        assert retry.raise_on_status is False  # a 500 is a ShipResult, not an exception
    finally:
        session.close()


def test_the_correlation_id_is_stamped_onto_every_panther_event(panther):
    from vibey.infrastructure.bootstrap.services.correlation_filter import CorrelationFilter

    h, _ = panther
    with CorrelationFilter.correlation_scope("abc-123"):
        h.emit(record())
    assert json.loads(h._buffer[-1])["p_correlation_id"] == "abc-123"


def test_a_full_panther_buffer_drops_and_counts(panther):
    h, _ = panther
    h._buffer = type(h._buffer)(maxlen=1)
    Counters._reset_counters()
    h.emit(record("a"))
    h.emit(record("b"))
    assert Counters.counter_snapshot()["panther.transport.dropped"] == 1


def test_without_requests_the_panther_transport_disables_itself(monkeypatch, caplog):
    from vibey.infrastructure.bootstrap.services.panther import Panther

    monkeypatch.setenv("PANTHER_API_HOST", "https://panther.example.com")
    monkeypatch.setenv("PANTHER_LOG_SOURCE_ID", "src")
    monkeypatch.setenv("PANTHER_LOG_SOURCE_TOKEN", "tok")
    session = RecordingHttpSession(construction_error=ImportError("no requests"))
    with caplog.at_level(logging.DEBUG):
        assert Panther.make_panther_handler(session_factory=session) is None
    assert "[panther] extra" in caplog.text
