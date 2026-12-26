# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The single-file executable's recipe (ADR-0019 step 2; sub-doctrine 2.b).

The frozen program must hold what `pip install vibey-engine` would: the whole `vibey` package
with its data, and the distribution's metadata. These tests hold the PyInstaller recipe and its
declared channel to the tree; the build itself needs PyInstaller from the index, so it is not
run here.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import ast
import os
import subprocess
import tomllib
from pathlib import Path

from vibey.infrastructure.gh.services.channels import Channels

REPO = Path(__file__).resolve().parents[2]
HOME = REPO / "packaging" / "single-file"
SPEC = HOME / "vibey.spec"
ENTRY = HOME / "entry.py"
BUILD = HOME / "build.sh"
PROJECT = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
RULE = "ADR-0019 step 2 / sub-doctrine 2.b"


def _assigned(name: str) -> object:
    for node in ast.parse(SPEC.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{RULE}: vibey.spec assigns no {name}")


def test_the_spec_freezes_every_package_the_wheel_ships() -> None:
    shipped = PROJECT["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    assert set(_assigned("PACKAGES")) == {Path(p).name for p in shipped}, RULE


def test_the_spec_carries_the_distributions_metadata_and_data() -> None:
    assert _assigned("DISTRIBUTION") == PROJECT["project"]["name"], RULE
    text = SPEC.read_text(encoding="utf-8")
    assert "copy_metadata(DISTRIBUTION, recursive=True)" in text, RULE
    assert "collect_data_files(package)" in text, RULE
    assert "collect_submodules(package)" in text, f"{RULE}: entry points are resolved by string"


def test_the_entry_script_dispatches_through_the_multi_call_dispatcher() -> None:
    text = ENTRY.read_text(encoding="utf-8")
    assert "multi_call_dispatcher import MultiCallDispatcher" in text, RULE
    assert "raise SystemExit(MultiCallDispatcher().main(sys.argv))" in text, RULE


def test_the_build_script_builds_from_the_wheel() -> None:
    text = BUILD.read_text(encoding="utf-8")
    for needed in (
        "uv build --wheel",
        '"pyinstaller>=6.10,<7"',
        "packaging/single-file/vibey.spec",
    ):
        assert needed in text, f"{RULE}: build.sh lacks {needed}"
    assert os.access(BUILD, os.X_OK), f"{RULE}: build.sh is not executable"
    assert subprocess.run(["bash", "-n", str(BUILD)], check=False).returncode == 0, RULE


def test_the_single_file_channel_is_declared() -> None:
    registry = Channels.channel_registry_loader().load(REPO / "packaging" / "channels.toml")
    found = [c for c in registry.channels if c.name == "single-file"]
    assert len(found) == 1, f"{RULE}: channel 'single-file' is not declared"
    channel = found[0]
    assert channel.publisher == "release-asset", RULE
    assert not channel.enabled, f"{RULE}: nothing uploads the assets yet"
    assert channel.assets == (
        "vibey-{version}-linux-x86_64",
        "vibey-{version}-linux-aarch64",
        "vibey-{version}-macos-arm64",
        "vibey-{version}-macos-x86_64",
    ), RULE
    assert set(channel.definition) == {p.relative_to(REPO).as_posix() for p in (ENTRY, SPEC, BUILD)}
