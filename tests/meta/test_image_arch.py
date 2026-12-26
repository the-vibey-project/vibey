# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The Arch Linux image keeps every promise the Debian image makes (8.h, ADR-0019).

ADR-0019 rules that the runnable OCI image is not exempt from 8.h: an Arch Linux variant is
built and contract-tested like the Debian one. A contract that exists for one image and not
the other, or a build input that drifts between the two files, would leave the Arch image
claiming more than CI checks, so both are pinned here.

These are collection contracts: module-level test functions are used on purpose
(ADR-0016), as in the neighbouring meta tests.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

REPO = Path(__file__).resolve().parents[2]
DEBIAN = REPO / "deploy" / "docker" / "Dockerfile"
ARCH = REPO / "deploy" / "docker" / "Dockerfile.arch"
CI = REPO / ".github" / "workflows" / "ci.yml"

PREFIX = "Image contract - "
SUFFIX = " (Arch Linux)"
#: Contracts that hold for the Arch image alone, with why the Debian image needs none.
ARCH_ONLY = {
    # Debian removes a system pip from a path the `command -v` contract already covers; the Arch
    # image copies a whole uv-managed Python, whose pip is a module `command -v` cannot see.
    PREFIX + "the copied Python carries no pip" + SUFFIX,
}


def _steps() -> list[dict[str, Any]]:
    workflow = yaml.safe_load(CI.read_text(encoding="utf-8"))
    return list(workflow["jobs"]["image"]["steps"])


def _names() -> list[str]:
    return [str(step.get("name", "")) for step in _steps()]


def missing_twins(names: list[str]) -> list[str]:
    """The Debian contract steps with no Arch twin."""
    return [
        name
        for name in names
        if name.startswith(PREFIX) and not name.endswith(SUFFIX) and name + SUFFIX not in names
    ]


def orphan_twins(names: list[str]) -> list[str]:
    """The Arch contract steps with no Debian original and no declared reason to exist."""
    return [
        name
        for name in names
        if name.startswith(PREFIX)
        and name.endswith(SUFFIX)
        and name.removesuffix(SUFFIX) not in names
        and name not in ARCH_ONLY
    ]


def _stages(path: Path) -> list[list[str]]:
    """The file's instructions per stage, continuation lines joined and comments dropped."""
    text = re.sub(r"\\\n", " ", path.read_text(encoding="utf-8"))
    stages: list[list[str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.upper().startswith("FROM "):
            stages.append([])
        if stages:
            stages[-1].append(stripped)
    return stages


def _context_copies(stage: list[str]) -> set[str]:
    return {
        source
        for line in stage
        if (match := re.match(r"COPY\s+(?!--from)(.*)", line))
        for source in match.group(1).split()[:-1]
    }


def _codex_pins(path: Path) -> list[str]:
    return re.findall(r"^ARG (CODEX_\S+)$", path.read_text(encoding="utf-8"), re.MULTILINE)


def test_the_twin_check_notices_a_removed_twin() -> None:
    names = [PREFIX + "a", PREFIX + "a" + SUFFIX, PREFIX + "b"]
    assert missing_twins(names) == [PREFIX + "b"]
    assert orphan_twins([PREFIX + "c" + SUFFIX]) == [PREFIX + "c" + SUFFIX]


def test_every_image_contract_has_an_arch_twin() -> None:
    assert [n for n in _names() if n.startswith(PREFIX)], "no image contract steps parsed"
    assert not missing_twins(_names())


def test_no_arch_contract_step_is_an_orphan() -> None:
    assert not orphan_twins(_names())


def test_arch_contract_steps_run_against_the_arch_image_alone() -> None:
    arch_steps = [s for s in _steps() if str(s.get("name", "")).endswith(SUFFIX) and "run" in s]
    assert arch_steps
    for step in arch_steps:
        assert "vibey:ci-arch" in step["run"], step["name"]
        assert not re.search(r"vibey:ci(?![-\w])", step["run"]), step["name"]


def test_the_arch_image_is_built_from_the_arch_dockerfile() -> None:
    step = next(s for s in _steps() if s.get("name") == "Build amd64" + SUFFIX)
    assert step["with"]["file"] == "deploy/docker/Dockerfile.arch"
    assert step["with"]["tags"] == "vibey:ci-arch"
    assert step["with"]["load"] is True
    # Its own cache scope: two `mode=max` caches in one scope would evict each other.
    assert "scope=arch" in step["with"]["cache-from"]
    assert "scope=arch" in step["with"]["cache-to"]


def test_the_arch_dockerfile_keeps_the_runtime_promises() -> None:
    build, runtime = _stages(ARCH)
    assert build[0].startswith("FROM archlinux:base-devel@sha256:")
    assert runtime[0].startswith("FROM archlinux:base@sha256:")
    joined = "\n".join(runtime)
    assert "USER vibey" in runtime
    assert "--uid 10001" in joined
    # catatonit stands in for tini, which Arch's official repositories do not carry.
    assert 'ENTRYPOINT ["/usr/bin/catatonit", "-g", "--", "vibey"]' in runtime
    assert "catatonit" in joined
    assert "base-devel" not in joined.removeprefix(runtime[0])
    assert "pacman -Scc --noconfirm" in joined
    assert "/var/cache/pacman/pkg" in joined


def test_arch_and_debian_build_the_same_sources() -> None:
    assert _context_copies(_stages(ARCH)[0]) == _context_copies(_stages(DEBIAN)[0])
    assert _context_copies(_stages(DEBIAN)[0])


def test_the_codex_pins_agree() -> None:
    assert len(_codex_pins(DEBIAN)) == 5
    assert _codex_pins(ARCH) == _codex_pins(DEBIAN)
