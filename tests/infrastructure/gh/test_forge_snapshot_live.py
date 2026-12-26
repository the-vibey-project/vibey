# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh forge-snapshot` against a real repository, read-only (#1592, part of #145).

Every other snapshot test answers from a fixture, so the suite can be green against a wire
the real forge never speaks. Each class has one opt-in test here: marked `network` (so it is
skipped unless `VIBEY_GH_NETWORK_TESTS=1`), and skipped again, naming the variable, unless a
repository is supplied. A capture only reads the forge; it writes under the test's own
temporary directory.

A run that skipped is not evidence (sub-doctrine 10.f):

    VIBEY_GH_NETWORK_TESTS=1 VIBEY_GH_SNAPSHOT_REPOSITORY=owner/name \\
    VIBEY_GH_SNAPSHOT_FORGE=github \\
    python -m pytest tests/infrastructure/gh/test_forge_snapshot_live.py -m network -rs -q

`VIBEY_GH_SNAPSHOT_FORGE` defaults to `github`, which reads through `gh`. Another forge is
reached as `[platform]` declares it, and the classes its adapter cannot list are skipped.
"""

from __future__ import annotations

import json
import os

import pytest

from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot

REPOSITORY_ENV = "VIBEY_GH_SNAPSHOT_REPOSITORY"
FORGE_ENV = "VIBEY_GH_SNAPSHOT_FORGE"


@pytest.mark.network
@pytest.mark.parametrize("name", [spec.name for spec in ForgeSnapshot.classes()])
def test_a_live_capture_of_the_class_is_read_and_verifies(tmp_path, name) -> None:
    repository = os.environ.get(REPOSITORY_ENV, "")
    if not repository:
        pytest.skip(f"set {REPOSITORY_ENV}=owner/name to capture a real repository")
    forge = os.environ.get(FORGE_ENV) or "github"
    out = str(tmp_path / "snap")
    args = ["forge-snapshot", "--out", out, "--repo", repository, "--forge", forge]

    Cli.main([*args, "--classes", name])
    manifest = json.loads((tmp_path / "snap" / "manifest.json").read_text(encoding="utf-8"))

    entry = manifest["classes"][name]
    if forge != "github" and "does not support" in entry["problem"]:
        pytest.skip(f"the {forge} adapter cannot list {name}")
    assert entry["status"] == "captured", entry["problem"]
    assert Cli.main(["forge-snapshot", "--verify", out]) == 0
