# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""npm and Cargo manifests carry the release version (ADR-0142)."""

import json
import subprocess
import tomllib
from pathlib import Path

import pytest

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.package_manifests import PackageManifests
from vibey.infrastructure.gh.services.versioning import Versioning

REPO = Path(__file__).resolve().parents[3]
CARGO = '[package]\nname = "x"\nversion = "1.0.0"\n\n[dependencies.y]\nversion = "9.9.9"\n'
CARGO_LOCK = (
    'version = 4\n\n[[package]]\nname = "dep"\nversion = "3.0.0"\nsource = "registry"\n\n'
    '[[package]]\nname = "x"\nversion = "1.0.0"\n\n[[package]]\nname = "x-c"\nversion = "1.0.0"\n'
)
NPM_LOCK = json.dumps(
    {
        "name": "x",
        "version": "1.0.0",
        "packages": {"": {"version": "1.0.0"}, "node_modules/dep": {"version": "3.0.0"}},
    }
)


def test_a_cargo_manifest_changes_its_own_version_and_no_dependency() -> None:
    written = PackageManifests().write("a/Cargo.toml", CARGO, "1.1.0")
    assert written == CARGO.replace("1.0.0", "1.1.0")
    assert PackageManifests().read("a/Cargo.toml", written) == "1.1.0"


def test_a_cargo_lock_changes_every_local_package_and_no_other() -> None:
    written = PackageManifests().write("Cargo.lock", CARGO_LOCK, "1.1.0")
    versions = {p["name"]: p["version"] for p in tomllib.loads(written)["package"]}
    assert versions == {"dep": "3.0.0", "x": "1.1.0", "x-c": "1.1.0"}
    assert PackageManifests().read("Cargo.lock", written) == "1.1.0"


def test_an_npm_lock_changes_both_places_that_state_it() -> None:
    written = json.loads(PackageManifests().write("package-lock.json", NPM_LOCK, "1.1.0"))
    assert written["version"] == written["packages"][""]["version"] == "1.1.0"
    assert written["packages"]["node_modules/dep"]["version"] == "3.0.0"


def test_an_npm_manifest_keeps_its_layout_and_refuses_a_version_that_is_not_its_own() -> None:
    manifests = PackageManifests()
    text = '{ "version": "1.0.0", "os": ["linux"] }'
    assert manifests.write("package.json", text, "1.1.0") == text.replace("1.0.0", "1.1.0")
    with pytest.raises(RuntimeError, match="its own version first"):
        manifests.write("package.json", '{"x": {"version": "3"}, "version": "1.0.0"}', "1.1.0")


@pytest.mark.parametrize(
    ("name", "text"),
    [("Cargo.toml", CARGO), ("Cargo.lock", CARGO_LOCK), ("package.json", '{"version": "1.0.0"}')],
)
def test_a_dev_build_is_spelled_as_semver(name: str, text: str) -> None:
    written = PackageManifests().write(name, text, "1.2.0.dev5")
    assert PackageManifests().read(name, written) == "1.2.0-dev.5"


def test_a_manifest_with_no_version_is_refused_and_reads_as_none() -> None:
    manifests = PackageManifests()
    with pytest.raises(RuntimeError, match=r"expected a \[package\] version"):
        manifests.write("Cargo.toml", '[package]\nname = "x"\n', "1.1.0")
    for name, text in {"Cargo.toml": "not toml", "Cargo.lock": "", "package.json": "{}"}.items():
        assert manifests.read(name, text) is None


def test_the_wrappers_are_released_at_the_engines_version() -> None:
    """Every manifest and lockfile a wrapper ships is a declared version file, and agrees."""
    manifests = PackageManifests()
    declared = {
        f for f in InfrastructureGhConfig.load_config(REPO).version_files if manifests.owns(f)
    }
    present = {
        str(path.relative_to(REPO))
        for client in (REPO / "clients").iterdir()
        for path in client.iterdir()
        if manifests.owns(path.name)
    }
    assert declared == present
    engine = tomllib.loads((REPO / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    for rel in declared:
        text = (REPO / rel).read_text("utf-8")
        assert manifests.read(rel, text) == engine, rel
        assert manifests.write(rel, text, engine) == text, f"{rel} would be reformatted"


def test_a_release_writes_and_reads_a_manifest_like_any_version_file(tmp_path: Path) -> None:
    (tmp_path / "Cargo.toml").write_text(CARGO, "utf-8")
    cfg = GhConfig(root=tmp_path, version_files=("Cargo.toml",))
    assert Versioning.apply_version(cfg, "1.1.0") == ["Cargo.toml"]
    assert Versioning.read_version(cfg) == "1.1.0"


def test_a_manifest_that_states_no_version_leaves_it_to_the_next_file(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{}", "utf-8")
    (tmp_path / "Cargo.toml").write_text(CARGO, "utf-8")
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x", "--no-gpg-sign"]):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.test"]
        hooks = ["-c", f"core.hooksPath={tmp_path / 'none'}"]
        subprocess.run(["git", *identity, *hooks, *args], cwd=tmp_path, check=True)
    cfg = GhConfig(root=tmp_path, version_files=("package.json", "Cargo.toml"))
    assert Versioning.read_version(cfg) == Versioning.read_version_at(cfg, "HEAD") == "1.0.0"
