# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import dataclasses

import pytest

from vibey.domain.engine.models.tier_config import TierConfig


def test_tier_config_satisfies_its_interface() -> None:
    assert isinstance(TierConfig(standard_n=100, mid_tier_n=1_000), TierConfig)


@pytest.mark.parametrize(("standard_n", "mid_tier_n"), [(-1, 0), (0, -1)])
def test_tier_config_rejects_negative_retention(standard_n: int, mid_tier_n: int) -> None:
    with pytest.raises(ValueError, match="cannot be negative"):
        TierConfig(standard_n=standard_n, mid_tier_n=mid_tier_n)


def test_the_standard_tier_keeps_at_least_one_raw_record() -> None:
    with pytest.raises(ValueError, match="standard_n must be >= 1"):
        TierConfig(standard_n=0, mid_tier_n=0)


def test_the_archive_tier_is_on_and_the_archival_node_is_off_by_default() -> None:
    config = TierConfig(standard_n=1, mid_tier_n=0)

    assert config.archive_tier is True
    assert config.archival_node is False


def test_an_archival_node_requires_the_archive_tier() -> None:
    with pytest.raises(ValueError, match="archival_node requires archive_tier"):
        TierConfig(standard_n=1, mid_tier_n=0, archive_tier=False, archival_node=True)


def test_the_archive_tier_can_be_turned_off_without_a_node() -> None:
    assert TierConfig(standard_n=1, mid_tier_n=0, archive_tier=False).archival_node is False


def test_the_old_single_flag_is_gone() -> None:
    assert "archival_enabled" not in {field.name for field in dataclasses.fields(TierConfig)}
