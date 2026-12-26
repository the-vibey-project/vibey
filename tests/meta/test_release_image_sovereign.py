# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The tested image digest is mirrored to the sovereign registry when one is declared.

Sub-doctrine 2.b and 8.b: the runnable image also goes to the sovereign forge's OCI registry.
Which host that is remains undecided (ADR-0097, proposed), so the channel is declared and off,
and the release says so instead of failing. The copy is by digest with the digests preserved,
so the mirror serves the contract-tested manifests and never a rebuild.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from vibey.infrastructure.gh.services.channel import Channel
from vibey.infrastructure.gh.services.channels import Channels

REPO = Path(__file__).resolve().parents[2]
REGISTRY_PATH = REPO / "packaging" / "channels.toml"
LOADER = Channels.channel_registry_loader()
CHANNEL = "oci-image-sovereign"
READ = "Read the sovereign registry declaration"
MIRROR = "Mirror the tested digest to the sovereign registry"
TAG = "Tag the tested digest as the release"
RULE = "sub-doctrines 2.b and 8.b / ADR-0097"


def _channel(path: Path = REGISTRY_PATH) -> Channel:
    found = [c for c in LOADER.load(path).channels if c.name == CHANNEL]
    assert len(found) == 1, f"{RULE}: channel {CHANNEL!r} is not declared"
    return found[0]


def _job() -> dict[str, Any]:
    channel = _channel()
    workflow = yaml.safe_load((REPO / channel.workflow).read_text(encoding="utf-8"))
    return workflow["jobs"][channel.job]


def _index(name: str) -> int:
    names = [s.get("name", "") for s in _job()["steps"]]
    assert name in names, f"{RULE}: the image job has no step {name!r}"
    return names.index(name)


def _step(name: str) -> dict[str, Any]:
    return _job()["steps"][_index(name)]


def test_the_mirror_follows_the_tested_tags() -> None:
    assert _index(TAG) < _index(READ) < _index(MIRROR), f"{RULE}: mirrored before tested"
    run = _step(MIRROR)["run"]
    assert "skopeo copy --all --preserve-digests" in run, f"{RULE}: not byte-identical"
    for tag in ('"${VERSION}${TAG_SUFFIX}"', '"main${TAG_SUFFIX}"', '"latest${TAG_SUFFIX}"'):
        assert tag in run, f"{RULE}: no {tag} tag"
    source = _step(MIRROR)["env"]["SOURCE"]
    assert source == "${{ steps.name.outputs.image }}@${{ steps.push.outputs.digest }}", RULE


def test_the_mirror_reads_its_secret_by_the_declared_name() -> None:
    credential = _channel().credential
    assert credential, f"{RULE}: the channel declares no credential"
    assert _step(MIRROR)["env"]["REGISTRY_TOKEN"] == f"${{{{ secrets.{credential} }}}}", RULE
    assert "secrets." not in _step(MIRROR)["run"], f"{RULE}: a secret inline in the script"


def _registry_text(enabled: bool, registry: str) -> str:
    """The real registry with the mirror channel's two switches set as asked."""
    head, mirror = REGISTRY_PATH.read_text(encoding="utf-8").split(f'name = "{CHANNEL}"')
    mirror = mirror.replace('registry = ""', f'registry = "{registry}"', 1)
    mirror = mirror.replace("enabled = false", f"enabled = {str(enabled).lower()}", 1)
    return f'{head}name = "{CHANNEL}"{mirror}'


def _declaration(cwd: Path) -> dict[str, str]:
    words = shlex.split(_step(READ)["run"])
    assert words[:2] == ["python3", "-c"], f"{RULE}: the reader is not python3 -c"
    done = subprocess.run(
        [sys.executable, "-I", "-c", words[2]],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    )
    return dict(line.split("=", 1) for line in done.stdout.splitlines())


@pytest.mark.parametrize(
    ("enabled", "registry", "expected"),
    [
        (False, "forge.example/acme/vibey", "false"),
        (True, "", "false"),
        (True, "forge.example/acme/vibey", "true"),
    ],
)
def test_the_inline_reader_agrees_with_the_family_loader(
    tmp_path: Path, enabled: bool, registry: str, expected: str
) -> None:
    """The job has no vibey-gh installed, so it re-reads the file; the two must agree."""
    path = tmp_path / "packaging" / "channels.toml"
    path.parent.mkdir()
    path.write_text(_registry_text(enabled, registry), encoding="utf-8")
    channel = _channel(path)
    assert (channel.enabled, channel.option("registry")) == (enabled, registry)
    read = _declaration(tmp_path)
    assert read == {
        "enabled": expected,
        "registry": channel.option("registry"),
        "user": channel.option("registry_user"),
    }


def test_an_undeclared_mirror_is_off(tmp_path: Path) -> None:
    (tmp_path / "packaging").mkdir()
    (tmp_path / "packaging" / "channels.toml").write_text("schema = 1\n", encoding="utf-8")
    assert _declaration(tmp_path)["enabled"] == "false"


def _mirror(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", "-c", _step(MIRROR)["run"]],
        env={"PATH": "/usr/bin:/bin", **env},
        capture_output=True,
        text=True,
        check=False,
    )


def test_a_disabled_mirror_is_a_notice_not_a_failure() -> None:
    done = _mirror({"ENABLED": "false"})
    assert done.returncode == 0 and "::notice::" in done.stdout, RULE


def test_a_failed_mirror_is_loud_and_cannot_fail_the_release_run() -> None:
    """github-release.yml follows only a successful Release, and a mirror is optional."""
    done = _mirror({"ENABLED": "true", "REGISTRY_TOKEN": ""})
    assert done.returncode == 1 and "::error::" in done.stdout, f"{RULE}: swallowed"
    assert _step(MIRROR)["continue-on-error"] is True, f"{RULE}: a mirror can stop the release"


def test_an_enabled_mirror_declares_a_probe() -> None:
    """Vacuous while the channel is off; it binds the change that turns it on."""
    channel = _channel()
    if channel.enabled:
        host = channel.option("registry").split("/")[0]
        assert channel.probe is not None and host in channel.probe.url, RULE


def test_the_new_run_blocks_are_valid_bash() -> None:
    for name in (READ, MIRROR):
        run = _step(name)["run"]
        assert subprocess.run(["bash", "-n"], input=run, text=True, check=False).returncode == 0
