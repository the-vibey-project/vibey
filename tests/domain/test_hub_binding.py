# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where the hub may listen, and the Host allowlist that defends against DNS rebinding."""

import pytest

from vibey.domain.engine.models.exposure import Exposure
from vibey.domain.engine.models.undeclared_exposure import UndeclaredExposure
from vibey.domain.engine.services.hub_binding import HubBinding
from vibey.domain.engine.services.interfaces.hub_binding_policy_interface import (
    HubBindingPolicyInterface,
)


def test_the_policy_meets_its_seam() -> None:
    assert isinstance(HubBinding.hub_binding(), HubBindingPolicyInterface)


@pytest.mark.parametrize(
    ("host", "loopback"),
    [
        ("localhost", True),
        ("127.8.9.10", True),
        ("::1", True),
        ("[::1]", True),
        ("192.168.1.20", False),
        ("0.0.0.0", False),  # nosec B104 - a value under test
        ("example.com", False),
    ],
)
def test_loopback_is_recognised(host: str, loopback: bool) -> None:
    assert HubBinding.hub_binding().is_loopback(host) is loopback


def test_loopback_by_default_and_the_lan_only_when_declared() -> None:
    assert HubBinding.hub_binding().resolve(None, lan_declared=False) == "127.0.0.1"
    assert HubBinding.hub_binding().resolve("::1", lan_declared=False) == "::1"
    assert HubBinding.hub_binding().resolve("192.168.1.20", lan_declared=True) == "192.168.1.20"
    with pytest.raises(UndeclaredExposure, match=r"\[hub\] lan = true"):
        HubBinding.hub_binding().resolve("0.0.0.0", lan_declared=False)  # nosec B104 - refused


def test_exposure_names_what_is_declared() -> None:
    assert HubBinding.hub_binding().exposure("127.0.0.1", lan_declared=False) is Exposure.LOOPBACK
    assert (
        HubBinding.hub_binding().exposure("192.168.1.20", lan_declared=True)
        is Exposure.DECLARED_LAN
    )
    assert (
        HubBinding.hub_binding().exposure("192.168.1.20", lan_declared=False) is Exposure.UNDECLARED
    )


def test_only_expected_hosts_are_admitted() -> None:
    allowed = HubBinding.hub_binding().allowed_hosts(8765, frozenset({"studio.local", "fe80::2"}))
    assert {
        "localhost",
        "127.0.0.1:8765",
        "[::1]:8765",
        "studio.local:8765",
        "[fe80::2]:8765",
    } <= allowed
    assert HubBinding.hub_binding().admits("LOCALHOST:8765", allowed)
    assert not HubBinding.hub_binding().admits(None, allowed)
    assert not HubBinding.hub_binding().admits("attacker.example:8765", allowed)
