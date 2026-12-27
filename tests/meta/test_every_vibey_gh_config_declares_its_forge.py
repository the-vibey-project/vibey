# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every tracked `.vibey-gh.toml` says which forge its repository lives on (#811).

The forge default is the sovereign `forgejo` and every other forge is declared-only (8.b,
12.c). `vibey-gh` reads the nearest config above its working directory, so a second tracked
project without `[platform]` would silently aim this GitHub repository at `forgejo.local`.

Module-level test functions rather than a class with an interface beside it (ADR-0016),
for the reason tests/meta/test_tools_matrix_covers_every_package.py gives: pytest collects
`test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path

import pytest

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

REPO = Path(__file__).resolve().parents[2]


def _tracked_configs() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", ".vibey-gh.toml", "*/.vibey-gh.toml"],
        cwd=REPO,
        capture_output=True,
        check=True,
        text=True,
    )
    return [REPO / name for name in listed.stdout.split("\0") if name]


CONFIGS = _tracked_configs()
NAMES = [path.relative_to(REPO).as_posix() for path in CONFIGS]


def test_this_repository_tracks_one_vibey_gh_project():
    assert sorted(NAMES) == [".vibey-gh.toml"], "a second project is added here on purpose"


@pytest.mark.parametrize("path", CONFIGS, ids=NAMES)
def test_every_tracked_config_declares_its_platform_table(path):
    platform = tomllib.loads(path.read_text(encoding="utf-8")).get("platform", {})
    assert "kind" in platform, f"{path} declares no [platform] kind"


@pytest.mark.parametrize("path", CONFIGS, ids=NAMES)
def test_every_tracked_config_resolves_to_github(path):
    platform = InfrastructureGhConfig.load_config(path.parent).platform
    assert (platform.kind, platform.host) == ("github", "")
