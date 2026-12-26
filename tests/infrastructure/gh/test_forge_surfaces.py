# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""vibey#1591 (part of #145): every surface of #145 Scope section 3 is accounted for.

#145 names seven surfaces of a forge beyond its issues and pull requests. Each must be a
class `forge-snapshot` captures or an exclusion it names with a reason, on Forgejo and on
GitHub, and a capture's manifest is where that has to show.
"""

import json
from pathlib import Path

import pytest

from vibey.infrastructure.gh.models.forge_read import ForgeRead
from vibey.infrastructure.gh.repositories.jsonl_snapshot_store import JsonlSnapshotStore
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.json_forge_inventory import JsonForgeInventory

# Surface, as #145 names it -> the forge-neutral classes that carry it.
SURFACES = {
    "actions": ("workflow-run", "check-run"),
    "security and quality": ("security-alert",),
    "projects": ("project",),
    "wiki": ("wiki",),
    "discussions": ("discussion",),
    "insights": ("traffic",),
    "settings": ("repository-metadata", "ruleset", "branch-protection"),
}


class _Reader:
    repository = "o/r"

    def __init__(self, forge: str) -> None:
        self.forge = forge

    def read(self, forge_class: str, since: str | None) -> ForgeRead:
        return ForgeRead(forge_class, forge_class)


@pytest.fixture(params=["forgejo", "github"])
def manifest(request: pytest.FixtureRequest, tmp_path: Path) -> dict:
    store = JsonlSnapshotStore(tmp_path, forge=request.param, repository="o/r")
    reader = _Reader(request.param)
    ForgeSnapshot(reader, store, inventory=JsonForgeInventory()).capture()
    return json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("surface", SURFACES)
def test_the_manifest_captures_or_names_every_class_of_the_surface(
    manifest: dict, surface: str
) -> None:
    captured = {
        name for name, entry in manifest["classes"].items() if entry["status"] == "captured"
    }
    named = {entry["class"] for entry in manifest["excluded"] if entry["reason"].strip()}

    assert set(SURFACES[surface]) <= captured | named


def test_the_manifest_leaves_nothing_the_forge_publishes_unaccounted_for(manifest: dict) -> None:
    assert manifest["inventory"]["unaccounted"] == []
    assert manifest["complete"] is True
