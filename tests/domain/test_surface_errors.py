# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The five surface-lane errors, each naming its remedy (ADR-0047 sections 2, 5 and 6,
issue #905)."""

import pytest

from vibey.domain.engine.contracts.malformed_surface_message import MalformedSurfaceMessage
from vibey.domain.engine.models.surface_lane_unavailable import SurfaceLaneUnavailable
from vibey.domain.engine.models.surface_operation_parked import SurfaceOperationParked
from vibey.domain.engine.models.surface_payload_too_large import SurfacePayloadTooLarge
from vibey.domain.engine.models.surface_transport_not_configured import (
    SurfaceTransportNotConfigured,
)
from vibey.domain.engine.models.vibey_error import VibeyError


def test_lane_unavailable_is_a_runtime_error_naming_the_serve_command() -> None:
    error = SurfaceLaneUnavailable("tracker", "no reply in 30s")
    assert isinstance(error, RuntimeError)
    assert isinstance(error, VibeyError)
    assert (error.surface, error.reason) == ("tracker", "no reply in 30s")
    assert str(error) == (
        "the tracker surface lane is unavailable: no reply in 30s. "
        "Start it with `vibey surface serve tracker`, and check the bus (VIBEY_BUS_AMQP_URL)."
    )


def test_parked_is_a_runtime_error_naming_the_dead_letters_command() -> None:
    error = SurfaceOperationParked("forge", "merge", "op-7")
    assert isinstance(error, RuntimeError)
    assert isinstance(error, VibeyError)
    assert (error.surface, error.operation, error.op_id) == ("forge", "merge", "op-7")
    assert "forge.merge (op op-7) is parked" in str(error)
    assert "`vibey surface dead-letters --surface forge`" in str(error)
    assert "`vibey surface requeue <id>`" in str(error)


def test_payload_too_large_names_the_key_and_the_variable() -> None:
    error = SurfacePayloadTooLarge("files", "put", 2048, 1024)
    assert isinstance(error, ValueError)
    assert isinstance(error, VibeyError)
    assert (error.surface, error.operation, error.size, error.limit) == ("files", "put", 2048, 1024)
    assert str(error) == (
        "files.put encodes to 2048 bytes, over the 1024-byte limit "
        "([surfaces] inline_max_bytes, VIBEY_SURFACES_INLINE_MAX_BYTES)"
    )


def test_transport_not_configured_names_both_remedies() -> None:
    error = SurfaceTransportNotConfigured()
    assert isinstance(error, VibeyError)
    assert str(error) == (
        '[surfaces] transport is "queue" (the default) but no AMQP URL is configured. Either\n'
        "  export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/\n"
        "(`vibey install --rabbitmq` installs a broker; `vibey surface serve --all` runs the "
        "lanes)\n"
        "or keep every surface in-process (sub-doctrine 8.f is then not held):\n"
        "  export VIBEY_SURFACES_TRANSPORT=direct"
    )


def test_malformed_message_keeps_its_reason() -> None:
    error = MalformedSurfaceMessage("unknown schema 'x/9'")
    assert isinstance(error, VibeyError)
    assert error.reason == "unknown schema 'x/9'"
    assert str(error) == "malformed surface message: unknown schema 'x/9'"


def test_each_error_is_catchable_as_the_family_it_extends() -> None:
    with pytest.raises(RuntimeError):
        raise SurfaceLaneUnavailable("tracker", "down")
    with pytest.raises(ValueError, match="byte limit"):
        raise SurfacePayloadTooLarge("files", "put", 2, 1)
