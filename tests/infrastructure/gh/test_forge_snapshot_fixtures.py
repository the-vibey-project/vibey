# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1592 (part of #145): no capture class without a fixture that exercises it.

A class added to `ForgeSnapshot.classes()` fails here until `World` seeds it, so it cannot
ship captured but never tried. Nothing leaves the machine.
"""

from __future__ import annotations

import pytest

from tests.infrastructure.gh.test_forge_snapshot import World, snapshot
from tests.infrastructure.gh.test_forge_snapshot_forges import FORGEJO_LISTS, forgejo_capture
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot

CLASSES = tuple(spec.name for spec in ForgeSnapshot.classes())


@pytest.mark.parametrize("name", CLASSES)
def test_the_github_fixtures_hold_something_of_every_class(fake_gh, tmp_path, name) -> None:
    fake_gh.script(World.seeded().answers())

    entry = snapshot(tmp_path).capture(classes=[name])["classes"][name]

    assert entry["status"] == "captured", entry["problem"]
    assert entry["observed"] > 0, f"World.seeded() has no {name}"


@pytest.mark.parametrize("name", CLASSES)
def test_the_forgejo_fixtures_hold_every_class_the_adapter_lists(tmp_path, name) -> None:
    entry = forgejo_capture(tmp_path)["classes"][name]

    # A class the adapter learns to list is no longer "could-not-look", and then needs a
    # fixture and a place in FORGEJO_LISTS. Reviews are walked but the adapter returns none.
    if name in FORGEJO_LISTS:
        assert entry["observed"] > 0
    elif name == "review":
        assert entry["observed"] == 0
    else:
        assert entry["status"] == "could-not-look"
