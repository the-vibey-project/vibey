# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""auto degrades, announced; rabbitmq never does (#740, ADR-0045 section 3)."""

import pytest

from vibey.infrastructure.engine.models.test_harness_not_configured import TestHarnessNotConfigured
from vibey.infrastructure.engine.services import test_harness_backend_resolver as hb
from vibey.infrastructure.engine.services.interfaces import (
    test_harness_backend_resolver_interface as hbi,
)

URL = "amqp://guest:guest@localhost:5672/"


class Probe:
    def __init__(self, reason: str | None) -> None:
        self.reason = reason
        self.calls = 0

    async def __call__(self) -> str | None:
        self.calls += 1
        return self.reason


@pytest.mark.parametrize(
    ("backend", "url", "reason", "expected", "probes"),
    [
        ("local", None, None, ("local", None), 0),
        ("local", URL, "down", ("local", None), 0),
        ("rabbitmq", URL, "down", ("rabbitmq", None), 0),
        ("auto", None, None, ("local", "backend=local (auto: no [bus] amqp_url is configured)"), 0),
        ("auto", "  ", None, ("local", "backend=local (auto: no [bus] amqp_url is configured)"), 0),
        ("auto", URL, None, ("rabbitmq", None), 1),
        ("auto", URL, "no consumer", ("local", "backend=local (auto: no consumer)"), 1),
    ],
)
async def test_resolver_table(
    backend: str,
    url: str | None,
    reason: str | None,
    expected: tuple[str, str | None],
    probes: int,
) -> None:
    probe = Probe(reason)
    resolved = await hb.TestHarnessBackendResolver().resolve(
        backend=backend, amqp_url=url, probe=probe
    )
    assert resolved == expected
    assert probe.calls == probes


@pytest.mark.parametrize("url", [None, "", "  "])
async def test_rabbitmq_without_a_url_names_both_remedies(url: str | None) -> None:
    probe = Probe(None)
    with pytest.raises(TestHarnessNotConfigured) as raised:
        await hb.TestHarnessBackendResolver().resolve(backend="rabbitmq", amqp_url=url, probe=probe)
    assert "export VIBEY_BUS_AMQP_URL=amqp://USER:PASS@HOST:5672/" in str(raised.value)
    assert "export VIBEY_HARNESS_BACKEND=local" in str(raised.value)
    assert probe.calls == 0


async def test_an_unknown_backend_is_refused() -> None:
    with pytest.raises(ValueError, match="'kafka'"):
        await hb.TestHarnessBackendResolver().resolve(
            backend="kafka", amqp_url=URL, probe=Probe(None)
        )


def test_resolver_satisfies_its_interface() -> None:
    assert isinstance(hb.TestHarnessBackendResolver(), hbi.TestHarnessBackendResolverInterface)
