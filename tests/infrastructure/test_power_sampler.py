# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Mains or battery on both platforms (#1178)."""

from pathlib import Path

import pytest

from vibey.infrastructure.gh.services.power_sampler import PowerSampler


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ("Now drawing from 'AC Power'\n -InternalBattery-0 100%", True),
        ("Now drawing from 'Battery Power'\n", False),
        ("Now drawing from 'UPS Power'\n", False),
        ("", None),
    ],
)
def test_macos_reads_pmset(said: str, expected: bool | None) -> None:
    asked: list[tuple[str, ...]] = []

    def run(argv: tuple[str, ...]) -> str:
        asked.append(argv)
        return said

    assert PowerSampler("Darwin", runner=run).on_ac() is expected
    assert asked == [("pmset", "-g", "batt")]


@pytest.mark.parametrize(
    ("supplies", "expected"),
    [
        ([("Mains", "0"), ("Mains", "1")], True),
        ([("Mains", "0"), ("Battery", "1")], False),
        ([("Battery", "1")], None),
        ([("Mains", None)], None),
        ([], None),
    ],
)
def test_linux_reads_the_mains_supplies(
    tmp_path: Path, supplies: list[tuple[str, str | None]], expected: bool | None
) -> None:
    for index, (kind, online) in enumerate(supplies):
        supply = tmp_path / f"s{index}"
        supply.mkdir()
        (supply / "type").write_text(f"{kind}\n", encoding="utf-8")
        if online is not None:
            (supply / "online").write_text(f"{online}\n", encoding="utf-8")
    assert PowerSampler("Linux", supplies=tmp_path).on_ac() is expected


def test_the_default_runner_says_nothing_for_a_command_that_does_not_exist() -> None:
    assert PowerSampler._run_through_fit(("vibey-no-such-command",)) == ""
