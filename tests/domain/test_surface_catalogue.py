# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The surface operation catalogue: the table agrees with the ports it describes (ADR-0047 §3)."""

from __future__ import annotations

import inspect
from typing import Any

import pytest

from vibey.application.engine.services.interfaces.blob_port_interface import BlobPortInterface
from vibey.application.engine.services.interfaces.cache_port_interface import CachePortInterface
from vibey.application.engine.services.interfaces.config_store_port_interface import (
    ConfigStorePortInterface,
)
from vibey.application.engine.services.interfaces.docs_port_interface import DocsPortInterface
from vibey.application.engine.services.interfaces.email_port_interface import EmailPortInterface
from vibey.application.engine.services.interfaces.files_port_interface import FilesPortInterface
from vibey.application.engine.services.interfaces.issue_tracker_port_interface import (
    IssueTrackerPortInterface,
)
from vibey.application.engine.services.interfaces.messaging_port_interface import (
    MessagingPortInterface,
)
from vibey.application.engine.services.interfaces.secrets_port_interface import SecretsPortInterface
from vibey.application.engine.services.interfaces.siem_port_interface import SiemPortInterface
from vibey.application.engine.services.interfaces.sms_port_interface import SmsPortInterface
from vibey.domain.engine.models.idempotency_class import IdempotencyClass
from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.param_kind import ParamKind
from vibey.domain.engine.models.param_spec import ParamSpec
from vibey.domain.engine.models.reply_mode import ReplyMode
from vibey.domain.engine.models.result_kind import ResultKind
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.interfaces.surface_catalogue_interface import (
    SurfaceCatalogueInterface,
)
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue

PORTS: dict[SurfaceName, Any] = {
    SurfaceName.TRACKER: IssueTrackerPortInterface,
    SurfaceName.DOCS: DocsPortInterface,
    SurfaceName.SECRETS: SecretsPortInterface,
    SurfaceName.FILES: FilesPortInterface,
    SurfaceName.EMAIL: EmailPortInterface,
    SurfaceName.SMS: SmsPortInterface,
    SurfaceName.MESSAGING: MessagingPortInterface,
    SurfaceName.CONFIGURATION: ConfigStorePortInterface,
    SurfaceName.CACHE: CachePortInterface,
    SurfaceName.BLOB: BlobPortInterface,
    SurfaceName.SIEM: SiemPortInterface,
}


def _row(surface: SurfaceName, operation: str) -> OperationSpec:
    return SurfaceCatalogue.catalogue().get(surface, operation)


def test_the_table_has_nineteen_rows_in_a_known_shape() -> None:
    assert len(SurfaceCatalogue.OPERATIONS) == 19
    assert {spec.surface for spec in SurfaceCatalogue.OPERATIONS} == set(SurfaceName)
    assert len({(spec.surface, spec.operation) for spec in SurfaceCatalogue.OPERATIONS}) == 19


@pytest.mark.parametrize(
    "spec", SurfaceCatalogue.OPERATIONS, ids=lambda spec: f"{spec.surface}.{spec.operation}"
)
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
    keyed = {
        (spec.surface, spec.operation) for spec in SurfaceCatalogue.OPERATIONS if spec.accepts_key
    }
    assert keyed == {
        (SurfaceName.TRACKER, "create_ticket"),
        (SurfaceName.DOCS, "create_page"),
        (SurfaceName.EMAIL, "send_email"),
        (SurfaceName.SMS, "send_sms"),
        (SurfaceName.MESSAGING, "send_message"),
        (SurfaceName.SIEM, "send_event"),
    }
    assert all(not spec.accepts_key for spec in SurfaceCatalogue.OPERATIONS if spec.is_read)


def test_guarded_and_native_rows_are_exactly_the_adr_s() -> None:
    guarded = {
        f"{s.surface}.{s.operation}"
        for s in SurfaceCatalogue.OPERATIONS
        if s.idempotency is IdempotencyClass.GUARDED
    }
    native = {
        f"{s.surface}.{s.operation}"
        for s in SurfaceCatalogue.OPERATIONS
        if s.idempotency is IdempotencyClass.NATIVE
    }
    assert guarded == {"docs.create_page", "email.send_email", "sms.send_sms"}
    assert native == {"tracker.create_ticket", "messaging.send_message", "siem.send_event"}


def test_sends_are_the_rows_that_only_accept() -> None:
    sends = {f"{s.surface}.{s.operation}" for s in SurfaceCatalogue.OPERATIONS if s.is_send}
    assert sends == {
        "email.send_email",
        "sms.send_sms",
        "messaging.send_message",
        "siem.send_event",
    }
    assert all(s.reply is ReplyMode.ANSWER for s in SurfaceCatalogue.OPERATIONS if s.is_read)


def test_sensitive_and_personal_parameters() -> None:
    sensitive = {
        f"{s.surface}.{s.operation}.{p.name}"
        for s in SurfaceCatalogue.OPERATIONS
        for p in s.params
        if p.sensitive
    }
    personal = {
        f"{s.surface}.{s.operation}.{p.name}"
        for s in SurfaceCatalogue.OPERATIONS
        for p in s.params
        if p.personal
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
    assert not any(
        p.sensitive and p.personal for s in SurfaceCatalogue.OPERATIONS for p in s.params
    )


def test_a_result_is_sensitive_where_it_returns_a_stored_value() -> None:
    sensitive = {
        f"{s.surface}.{s.operation}" for s in SurfaceCatalogue.OPERATIONS if s.result_sensitive
    }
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
    ping = SurfaceCatalogue.catalogue().get(surface, SurfaceCatalogue.PING_OPERATION)
    assert ping.reply is ReplyMode.ANSWER
    assert ping.idempotency is IdempotencyClass.READ and ping.is_read
    assert ping.result is ResultKind.MAPPING
    assert ping.params == ()
    assert ping.surface is surface
    assert all(
        spec.operation != SurfaceCatalogue.PING_OPERATION
        for spec in SurfaceCatalogue.catalogue().for_surface(surface)
    )


def test_unknown_operation_is_a_key_error_naming_the_surface() -> None:
    with pytest.raises(KeyError) as raised:
        SurfaceCatalogue.catalogue().get(SurfaceName.CACHE, "flush")
    assert "cache" in str(raised.value) and "flush" in str(raised.value)
    with pytest.raises(KeyError):
        SurfaceCatalogue.catalogue().get(
            SurfaceName.DOCS, "get"
        )  # a real name, on the wrong surface


def test_for_surface_and_surfaces() -> None:
    assert [
        spec.operation for spec in SurfaceCatalogue.catalogue().for_surface(SurfaceName.CACHE)
    ] == [
        "get",
        "set",
        "delete",
    ]
    assert SurfaceCatalogue.catalogue().surfaces() == tuple(SurfaceName)
    assert len(SurfaceCatalogue.catalogue().surfaces()) == 11
    assert (
        sum(len(SurfaceCatalogue.catalogue().for_surface(surface)) for surface in SurfaceName) == 19
    )


def test_parse_surface_refuses_the_bus_and_unknown_names() -> None:
    assert SurfaceCatalogue.catalogue().parse_surface(" Tracker ") is SurfaceName.TRACKER
    with pytest.raises(ValueError) as bus:
        SurfaceCatalogue.catalogue().parse_surface(" Bus ")
    assert str(bus.value) == SurfaceCatalogue.BUS_EXEMPT_MESSAGE
    with pytest.raises(ValueError) as unknown:
        SurfaceCatalogue.catalogue().parse_surface("nope")
    message = str(unknown.value)
    assert "nope" in message and all(surface.value in message for surface in SurfaceName)


def test_config_table_names_the_vibey_toml_table() -> None:
    assert SurfaceName.CONFIGURATION.config_table == "config_store"
    assert all(s.config_table == s.value for s in SurfaceName if s is not SurfaceName.CONFIGURATION)


def test_duplicate_rows_are_refused() -> None:
    with pytest.raises(ValueError, match="two rows"):
        SurfaceCatalogue((SurfaceCatalogue.OPERATIONS[0], SurfaceCatalogue.OPERATIONS[0]))


def test_a_smaller_table_is_served_as_given() -> None:
    catalogue = SurfaceCatalogue((SurfaceCatalogue.OPERATIONS[0],))
    assert catalogue.for_surface(SurfaceName.TRACKER) == (SurfaceCatalogue.OPERATIONS[0],)
    assert catalogue.for_surface(SurfaceName.CACHE) == ()


def test_catalogue_satisfies_its_interface() -> None:
    assert isinstance(SurfaceCatalogue.catalogue(), SurfaceCatalogueInterface)
    assert isinstance(SurfaceCatalogue(), SurfaceCatalogueInterface)
