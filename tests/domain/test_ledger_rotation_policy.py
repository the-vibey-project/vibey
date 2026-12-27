# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`[ledger]`: which window of a project's ledger is due to be sealed (vibey#114)."""

import pytest

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.ledger_window import LedgerWindow
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.ledger_rotation_policy import LedgerRotationPolicy
from vibey.domain.engine.services.publication_policy import PublicationPolicy
from vibey.infrastructure.engine.services.ledger_segment_codec import LedgerSegmentCodec


@pytest.mark.parametrize("config", [{}, {"ledger": {}}])
def test_rotation_is_off_until_standard_n_is_declared(config: dict[str, object]) -> None:
    policy = LedgerRotationPolicy.from_config(config)

    assert policy.standard_n is None
    assert policy.next_window(latest_seq=10**9, sealed_through=0) is None


def test_declared_keys_are_read() -> None:
    policy = LedgerRotationPolicy.from_config(
        {"ledger": {"standard_n": 10, "segment_records": 64, "codec": "jsonl+zlib"}}
    )

    assert (policy.standard_n, policy.segment_records) == (10, 64)
    assert policy.codec == LedgerSegmentCodec.JSONL_ZLIB


@pytest.mark.parametrize(
    ("latest_seq", "sealed_through", "window"),
    [
        (73, 0, None),
        (74, 0, LedgerWindow(1, 64)),
        (137, 64, None),
        (138, 64, LedgerWindow(65, 128)),
    ],
)
def test_the_next_whole_window_older_than_the_raw_tier_is_due(
    latest_seq: int, sealed_through: int, window: LedgerWindow | None
) -> None:
    policy = LedgerRotationPolicy(standard_n=10, segment_records=64)

    assert policy.next_window(latest_seq=latest_seq, sealed_through=sealed_through) == window


def test_a_window_names_itself_by_its_range() -> None:
    assert LedgerWindow(65, 128).subject == "65-128"


@pytest.mark.parametrize(
    ("table", "field"),
    [
        (3, "ledger"),
        ({"retire": True}, "ledger.retire"),
        ({"standard_n": 0}, "ledger.standard_n"),
        ({"standard_n": True}, "ledger.standard_n"),
        ({"standard_n": "5"}, "ledger.standard_n"),
        ({"segment_records": 63}, "ledger.segment_records"),
        ({"segment_records": 1.5}, "ledger.segment_records"),
        ({"codec": "zstd"}, "ledger.codec"),
    ],
)
def test_a_table_that_cannot_be_honoured_is_refused(table: object, field: str) -> None:
    with pytest.raises(ConfigError) as refused:
        LedgerRotationPolicy.from_config({"ledger": table})

    assert refused.value.path == field


def test_vibey_toml_carries_the_table() -> None:
    assert (
        Config.parse_config(
            {"project": {"name": "x"}, "ledger": {"standard_n": 5}}
        ).ledger.standard_n
        == 5
    )
    with pytest.raises(ConfigError):
        Config.parse_config({"project": {"name": "x"}, "ledger": {"codec": "none"}})


def test_the_seal_is_not_published() -> None:
    assert EventKind.LEDGER_SEGMENT_SEALED not in PublicationPolicy.DEFAULT_ALLOWLIST
