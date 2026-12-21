# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The surface operation catalogue: the table agrees with the ports it describes (ADR-0047 §3)."""

from __future__ import annotations

import inspect
from typing import Any

import pytest

from vibey.application.engine.interfaces.blob import BlobPort
from vibey.application.engine.interfaces.cache import CachePort
from vibey.application.engine.interfaces.config_store import ConfigStorePort
from vibey.application.engine.interfaces.docs import DocsPort
from vibey.application.engine.interfaces.email import EmailPort
from vibey.application.engine.interfaces.files import FilesPort
from vibey.application.engine.interfaces.messaging import MessagingPort
from vibey.application.engine.interfaces.secrets import SecretsPort
from vibey.application.engine.interfaces.siem import SiemPort
from vibey.application.engine.interfaces.sms import SmsPort
from vibey.application.engine.interfaces.tracker import IssueTrackerPort
from vibey.domain.engine.interfaces import SurfaceCatalogueInterface
from vibey.domain.engine.surface_catalogue import (
    BUS_EXEMPT_MESSAGE,
    CATALOGUE,
    OPERATIONS,
    PING_OPERATION,
    IdempotencyClass,
    OperationSpec,
    ParamKind,
    ParamSpec,
    ReplyMode,
    ResultKind,
    SurfaceCatalogue,
    SurfaceName,
)

PORTS: dict[SurfaceName, Any] = {
    SurfaceName.TRACKER: IssueTrackerPort,
    SurfaceName.DOCS: DocsPort,
    SurfaceName.SECRETS: SecretsPort,
    SurfaceName.FILES: FilesPort,
    SurfaceName.EMAIL: EmailPort,
    SurfaceName.SMS: SmsPort,
    SurfaceName.MESSAGING: MessagingPort,
    SurfaceName.CONFIGURATION: ConfigStorePort,
    SurfaceName.CACHE: CachePort,
    SurfaceName.BLOB: BlobPort,
    SurfaceName.SIEM: SiemPort,
}


def _row(surface: SurfaceName, operation: str) -> OperationSpec:
    return CATALOGUE.get(surface, operation)


def test_the_table_has_nineteen_rows_in_a_known_shape() -> None:
    assert len(OPERATIONS) == 19
    assert {spec.surface for spec in OPERATIONS} == set(SurfaceName)
    assert len({(spec.surface, spec.operation) for spec in OPERATIONS}) == 19


@pytest.mark.parametrize("spec", OPERATIONS, ids=lambda spec: f"{spec.surface}.{spec.operation}")
def test_every_row_names_a_port_method_with_the_same_parameters(spec: OperationSpec) -> None:
    port = PORTS[spec.surface]
    assert hasattr(port, spec.operation), f"{port.__name__} has no {spec.operation}"
    parameters = [
        name
        for name in inspect.signature(getattr(port, spec.operation)).parameters
        if name not in ("self", "idempotency_key")
    ]
    assert [param.name for param in spec.params] == parameters


def test_a_row_accepts_a_key_only_where_a_replay_must_be_recognised() -> None:
    keyed = {(spec.surface, spec.operation) for spec in OPERATIONS if spec.accepts_key}
    assert keyed == {
        (SurfaceName.TRACKER, "create_ticket"),
        (SurfaceName.DOCS, "create_page"),
        (SurfaceName.EMAIL, "send_email"),
        (SurfaceName.SMS, "send_sms"),
        (SurfaceName.MESSAGING, "send_message"),
        (SurfaceName.SIEM, "send_event"),
    }
    assert all(not spec.accepts_key for spec in OPERATIONS if spec.is_read)


def test_guarded_and_native_rows_are_exactly_the_adr_s() -> None:
    guarded = {
        f"{s.surface}.{s.operation}"
        for s in OPERATIONS
        if s.idempotency is IdempotencyClass.GUARDED
    }
    native = {
        f"{s.surface}.{s.operation}" for s in OPERATIONS if s.idempotency is IdempotencyClass.NATIVE
    }
    assert guarded == {"docs.create_page", "email.send_email", "sms.send_sms"}
    assert native == {"tracker.create_ticket", "messaging.send_message", "siem.send_event"}


def test_sends_are_the_rows_that_only_accept() -> None:
    sends = {f"{s.surface}.{s.operation}" for s in OPERATIONS if s.is_send}
    assert sends == {
        "email.send_email",
        "sms.send_sms",
        "messaging.send_message",
        "siem.send_event",
    }
    assert all(s.reply is ReplyMode.ANSWER for s in OPERATIONS if s.is_read)


def test_sensitive_and_personal_parameters() -> None:
    sensitive = {
        f"{s.surface}.{s.operation}.{p.name}" for s in OPERATIONS for p in s.params if p.sensitive
    }
    personal = {
        f"{s.surface}.{s.operation}.{p.name}" for s in OPERATIONS for p in s.params if p.personal
    }
    assert sensitive == {
        "secrets.set_secret.value",
        "configuration.create_config.value",
        "cache.set.value",
    }
    assert personal == {
        "email.send_email.to_addr",
        "email.send_email.subject",
        "email.send_email.body",
        "sms.send_sms.phone_number",
        "sms.send_sms.message",
        "messaging.send_message.message",
        "siem.send_event.event",
    }
    assert not any(p.sensitive and p.personal for s in OPERATIONS for p in s.params)


def test_a_result_is_sensitive_where_it_returns_a_stored_value() -> None:
    sensitive = {f"{s.surface}.{s.operation}" for s in OPERATIONS if s.result_sensitive}
    assert sensitive == {"secrets.get_secret", "configuration.get_config", "cache.get"}


def test_a_param_and_a_result_have_the_declared_kinds() -> None:
    assert _row(SurfaceName.BLOB, "put_blob").params[3] == ParamSpec(
        "content_type", ParamKind.OPTIONAL_STR
    )
    assert _row(SurfaceName.CACHE, "set").params[2].kind is ParamKind.OPTIONAL_INT
    assert _row(SurfaceName.SIEM, "send_event").params[1].kind is ParamKind.MAPPING
    assert _row(SurfaceName.CACHE, "get").result is ResultKind.OPTIONAL_STR
    assert _row(SurfaceName.FILES, "download_file").result is ResultKind.BYTES


@pytest.mark.parametrize("surface", list(SurfaceName))
def test_ping_is_answered_for_every_surface(surface: SurfaceName) -> None:
    ping = CATALOGUE.get(surface, PING_OPERATION)
    assert ping.reply is ReplyMode.ANSWER
    assert ping.idempotency is IdempotencyClass.READ and ping.is_read
    assert ping.result is ResultKind.MAPPING
    assert ping.params == ()
    assert ping.surface is surface
    assert all(spec.operation != PING_OPERATION for spec in CATALOGUE.for_surface(surface))


def test_unknown_operation_is_a_key_error_naming_the_surface() -> None:
    with pytest.raises(KeyError) as raised:
        CATALOGUE.get(SurfaceName.CACHE, "flush")
    assert "cache" in str(raised.value) and "flush" in str(raised.value)
    with pytest.raises(KeyError):
        CATALOGUE.get(SurfaceName.DOCS, "get")  # a real name, on the wrong surface


def test_for_surface_and_surfaces() -> None:
    assert [spec.operation for spec in CATALOGUE.for_surface(SurfaceName.CACHE)] == [
        "get",
        "set",
        "delete",
    ]
    assert CATALOGUE.surfaces() == tuple(SurfaceName)
    assert len(CATALOGUE.surfaces()) == 11
    assert sum(len(CATALOGUE.for_surface(surface)) for surface in SurfaceName) == 19


def test_parse_surface_refuses_the_bus_and_unknown_names() -> None:
    assert CATALOGUE.parse_surface(" Tracker ") is SurfaceName.TRACKER
    with pytest.raises(ValueError) as bus:
        CATALOGUE.parse_surface(" Bus ")
    assert str(bus.value) == BUS_EXEMPT_MESSAGE
    with pytest.raises(ValueError) as unknown:
        CATALOGUE.parse_surface("nope")
    message = str(unknown.value)
    assert "nope" in message and all(surface.value in message for surface in SurfaceName)


def test_config_table_names_the_vibey_toml_table() -> None:
    assert SurfaceName.CONFIGURATION.config_table == "config_store"
    assert all(s.config_table == s.value for s in SurfaceName if s is not SurfaceName.CONFIGURATION)


def test_duplicate_rows_are_refused() -> None:
    with pytest.raises(ValueError, match="two rows"):
        SurfaceCatalogue((OPERATIONS[0], OPERATIONS[0]))


def test_a_smaller_table_is_served_as_given() -> None:
    catalogue = SurfaceCatalogue((OPERATIONS[0],))
    assert catalogue.for_surface(SurfaceName.TRACKER) == (OPERATIONS[0],)
    assert catalogue.for_surface(SurfaceName.CACHE) == ()


def test_catalogue_satisfies_its_interface() -> None:
    assert isinstance(CATALOGUE, SurfaceCatalogueInterface)
    assert isinstance(SurfaceCatalogue(), SurfaceCatalogueInterface)
