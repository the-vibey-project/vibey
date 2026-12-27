# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`AcpSettings` refuses an invalid value however it is built (SP-ACP)."""

import dataclasses
import math

import pytest

from vibey.domain.engine.models.hub_scope import HubScope
from vibey.domain.engine.models.invalid_acp_settings import InvalidAcpSettings
from vibey.domain.engine.models.modes import Modes
from vibey.domain.engine.models.settings import Settings
from vibey.domain.engine.models.vibey_error import VibeyError
from vibey.domain.engine.services.acp_settings import AcpSettings


def test_the_defaults_are_valid() -> None:
    assert AcpSettings().default_mode in AcpSettings().modes


def test_mode_ids_are_defined_once() -> None:
    assert set(Settings.KNOWN_MODES) == set(Modes.MODE_CATALOGUE) == set(Modes.MODE_SCOPES)


def test_no_mode_holds_spend_bump_or_workflows() -> None:
    for scopes in Modes.MODE_SCOPES.values():
        assert not scopes & {HubScope.SPEND, HubScope.BUMP, HubScope.WORKFLOWS}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("install_postgres", "yes"),
        ("searxng", "yes"),
        ("searxng", "always"),
        ("restart", "never"),
        ("services", ("delivery",)),
        ("services", ("hub", "hub")),
        ("modes", ()),
        ("modes", ("observe", "spend")),
        ("modes", ("drive", "drive")),
        ("default_mode", "spend"),
        ("reject_words", ("",)),
        ("reject_words", ("No",)),
        ("live_poll_seconds", math.nan),
        ("live_poll_seconds", math.inf),
        ("cancel_grace_seconds", -math.inf),
        ("cancel_grace_seconds", -0.5),
        *[(key, minimum - 1) for key, minimum in Settings.INTEGER_MINIMA.items()],
        *[(key, minimum - 0.1) for key, minimum in Settings.FLOAT_MINIMA.items()],
    ],
)
def test_direct_construction_refuses_invalid_values_by_name(field: str, value: object) -> None:
    with pytest.raises(InvalidAcpSettings, match=field) as error:
        dataclasses.replace(AcpSettings(), **{field: value})
    assert isinstance(error.value, VibeyError)


def test_default_mode_must_be_among_the_modes() -> None:
    with pytest.raises(InvalidAcpSettings, match="default_mode"):
        AcpSettings(modes=("observe",))
    assert AcpSettings(modes=("observe",), default_mode="observe").modes == ("observe",)


def test_the_replay_bound_keeps_a_load_inside_the_hubs_burst() -> None:
    assert AcpSettings().replay_events_max == 2000
    assert AcpSettings(replay_events_max=10_000).replay_events_max == 10_000
    with pytest.raises(InvalidAcpSettings, match="replay_events_max must be at most 10000"):
        AcpSettings(replay_events_max=10_001)
