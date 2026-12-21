# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The surface lanes' broker names (ADR-0047 section 4, issue #907)."""

import inspect

import pytest

from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.interfaces.surface_queue_names_interface import (
    SurfaceQueueNamesInterface,
)
from vibey.domain.engine.services.surface_queue_names import SurfaceQueueNames

PREFIXES = ("vibey", "acme")


@pytest.mark.parametrize("prefix", PREFIXES)
@pytest.mark.parametrize("surface", list(SurfaceName))
def test_names_table(prefix: str, surface: SurfaceName) -> None:
    names = SurfaceQueueNames(prefix)
    s = surface.value
    assert names.prefix() == prefix
    assert names.request_exchange() == f"{prefix}.surface"
    assert names.dead_exchange() == f"{prefix}.surface.dlx"
    assert names.write_queue(surface) == f"{prefix}.surface.{s}"
    assert names.read_queue(surface) == f"{prefix}.surface.{s}.read"
    assert names.dead_queue(surface) == f"{prefix}.surface.{s}.dead"
    assert names.lock_queue(surface) == f"{prefix}.surface.{s}.lock"
    assert names.write_key(surface) == s
    assert names.read_key(surface) == f"{s}.read"


def test_there_are_eleven_surfaces() -> None:
    assert len(SurfaceName) == 11


def test_public_methods_are_exactly_the_table() -> None:
    public = {
        n for n, _ in inspect.getmembers(SurfaceQueueNames, inspect.isfunction) if n[0] != "_"
    }
    assert public == {
        "prefix",
        "request_exchange",
        "dead_exchange",
        "write_queue",
        "read_queue",
        "dead_queue",
        "lock_queue",
        "write_key",
        "read_key",
    }


def test_the_default_prefix_is_vibey() -> None:
    assert SurfaceQueueNames.surface_queue_names().prefix() == "vibey"


@pytest.mark.parametrize("prefix", ["Vibey", "a" * 33, "", "1abc", "a.b", "a b"])
def test_prefix_is_validated(prefix: str) -> None:
    with pytest.raises(ValueError, match="must match"):
        SurfaceQueueNames(prefix)


def test_a_prefix_at_the_limits_is_accepted() -> None:
    assert SurfaceQueueNames("a" * 32).prefix() == "a" * 32
    assert SurfaceQueueNames("a-b_9").prefix() == "a-b_9"


@pytest.mark.parametrize("prefix", PREFIXES)
def test_names_stay_inside_the_surface_segment(prefix: str) -> None:
    names = SurfaceQueueNames(prefix)
    for surface in SurfaceName:
        broker_names = [
            names.request_exchange(),
            names.dead_exchange(),
            names.write_queue(surface),
            names.read_queue(surface),
            names.dead_queue(surface),
            names.lock_queue(surface),
        ]
        for name in broker_names:
            assert name.startswith(f"{prefix}.surface")
            assert not name.startswith((f"{prefix}.jobs", f"{prefix}.tests", f"{prefix}.runs"))


def test_every_queue_name_is_distinct() -> None:
    names = SurfaceQueueNames()
    queues = [
        queue
        for surface in SurfaceName
        for queue in (
            names.write_queue(surface),
            names.read_queue(surface),
            names.dead_queue(surface),
            names.lock_queue(surface),
        )
    ]
    assert len(queues) == len(set(queues)) == 44


def test_names_satisfy_their_interface() -> None:
    assert isinstance(SurfaceQueueNames(), SurfaceQueueNamesInterface)
    assert isinstance(SurfaceQueueNames.surface_queue_names(), SurfaceQueueNamesInterface)
