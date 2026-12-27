# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`LockfileVersions`, and the software probe's `locked_pins` (#134)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.fakes.automation_drift import ScriptedAutomationDrift
from tests.fakes.installed_distributions import ScriptedDistributions
from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.estimate_config import EstimateConfig
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.interfaces.lockfile_versions_interface import (
    LockfileVersionsInterface,
)
from vibey.infrastructure.gh.services.lockfile_versions import LockfileVersions
from vibey.infrastructure.gh.services.software_probe import SoftwareProbe

LOCK = """
[[package]]
name = "ruff"
version = "0.16.3"

[[package]]
name = "Import_Linter"
version = "2.1"

[[package]]
name = "forked"
version = "1"

[[package]]
name = "forked"
version = "2"

[[package]]
name = "editable"
"""


def stability(
    tmp_path: Path,
    versions: dict[str, str],
    *,
    lock: str | None = LOCK,
    **estimate: object,
) -> Coordinate:
    if lock is not None:
        (tmp_path / "uv.lock").write_text(lock, encoding="utf-8")
    config = EstimateConfig.from_table(estimate)
    probe = SoftwareProbe(
        GhConfig(root=tmp_path, estimate=config),
        pins=config.pins,
        distributions=ScriptedDistributions(versions),
        drift=ScriptedAutomationDrift(),
    )
    return probe.measure((), offline=True, at=5.0)[0]


def test_the_lock_is_read_by_normalised_name(tmp_path: Path) -> None:
    (tmp_path / "uv.lock").write_text(LOCK, encoding="utf-8")
    reader = LockfileVersions()

    assert isinstance(reader, LockfileVersionsInterface)
    assert reader.read(tmp_path / "uv.lock") == {
        "ruff": frozenset({"0.16.3"}),
        "import-linter": frozenset({"2.1"}),
        "forked": frozenset({"1", "2"}),
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [("", "no \\[\\[package\\]\\] tables"), ("package = [1]", "not a table")],
)
def test_a_file_that_is_not_a_lock_is_refused(tmp_path: Path, text: str, message: str) -> None:
    (tmp_path / "uv.lock").write_text(text, encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        LockfileVersions().read(tmp_path / "uv.lock")


def test_locked_and_written_pins_are_judged_together(tmp_path: Path) -> None:
    read = stability(
        tmp_path,
        {"ruff": "0.16.3", "import-linter": "2.0", "forked": "2", "vibey": "3.0.0"},
        locked_pins=["ruff", "import-linter", "forked"],
        pins={"vibey": "3.0.0"},
    )

    assert read.value == 0.75
    assert "pins: 3 of 4 installed" in read.source
    assert "import-linter pinned 2.1, 2.0 installed" in read.source


def test_a_forked_lock_names_every_version_it_allows(tmp_path: Path) -> None:
    read = stability(tmp_path, {}, locked_pins=["forked"])

    assert read.value == 0.0
    assert "forked pinned 1 or 2, not installed" in read.source


@pytest.mark.parametrize("lock", [None, "not toml ["])
def test_an_unreadable_lock_is_unknown(tmp_path: Path, lock: str | None) -> None:
    read = stability(tmp_path, {}, lock=lock, locked_pins=["ruff"])

    assert read.value is None
    assert read.source.startswith("the lockfile uv.lock could not be read")


def test_a_pin_the_lock_does_not_resolve_leaves_the_share_unknown(tmp_path: Path) -> None:
    read = stability(tmp_path, {"ruff": "0.16.3"}, locked_pins=["ruff", "editable", "absent"])

    assert read.value is None
    assert "resolves no version for editable, absent" in read.source


def test_the_lock_path_is_configuration(tmp_path: Path) -> None:
    (tmp_path / "other.lock").write_text(LOCK, encoding="utf-8")

    read = stability(
        tmp_path, {"ruff": "0.16.3"}, lock=None, locked_pins=["ruff"], pin_lock="other.lock"
    )

    assert read.value == 1.0


@pytest.mark.parametrize(
    ("table", "error", "message"),
    [
        ({"locked_pins": "ruff"}, TypeError, "must be a list of distribution names"),
        ({"locked_pins": [1]}, TypeError, "must be a list of distribution names"),
        ({"locked_pins": ["a", "a"]}, ValueError, "entries must be unique"),
        ({"locked_pins": ["a"], "pins": {"a": "1"}}, ValueError, "both name"),
        ({"pin_lock": " "}, ValueError, "non-empty path"),
    ],
)
def test_malformed_locked_pins_are_refused(
    table: dict[str, object], error: type[Exception], message: str
) -> None:
    with pytest.raises(error, match=message):
        EstimateConfig.from_table(table)
