# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""A release pushes the runnable image it contract-tested (sub-doctrine 2.b, ADR-0019 step 1).

The release job builds both architectures under a `sha-` tag only, runs CI's own
`Image contract - ` steps on the pushed digest, and only then gives that digest the release
tags. These tests hold the job to `ci.yml`, so a contract changed in one place and not the
other fails here instead of letting the release prove less than CI does.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import yaml

from vibey.infrastructure.gh.services.channels import Channels

REPO = Path(__file__).resolve().parents[2]
REGISTRY = Channels.channel_registry_loader().load(REPO / "packaging" / "channels.toml")
RULE = "ADR-0019 step 1 / sub-doctrine 2.b"
CONTRACT = "Image contract - "


def _jobs(workflow: str) -> dict[str, Any]:
    return yaml.safe_load((REPO / workflow).read_text(encoding="utf-8"))["jobs"]


def _contract_steps(job: dict[str, Any]) -> list[tuple[str, str]]:
    return [(s["name"], s["run"]) for s in job["steps"] if s.get("name", "").startswith(CONTRACT)]


ARCH_DOCKERFILE = "deploy/docker/Dockerfile.arch"
ARCH_SUFFIX = " (Arch Linux)"


def _ci_contracts(dockerfile: str) -> list[tuple[str, str]]:
    """CI's contract steps for one variant: the Arch ones end ` (Arch Linux)`."""
    steps = _contract_steps(_jobs(".github/workflows/ci.yml")["image"])
    arch = dockerfile == ARCH_DOCKERFILE
    return [(name, run) for name, run in steps if name.endswith(ARCH_SUFFIX) is arch]


def _image_jobs() -> list[dict[str, Any]]:
    """The one release job of each declared image channel."""
    found = []
    channels = [c for c in REGISTRY.channels if c.ecosystem == "oci-image"]
    assert channels, f"{RULE}: no oci-image channel is declared"
    for channel in channels:
        jobs = [
            job
            for job in _jobs(channel.workflow).values()
            if job.get("env", {}).get("DOCKERFILE") == channel.definition[0]
            and job.get("env", {}).get("TAG_SUFFIX") == channel.option("tag_suffix")
        ]
        assert len(jobs) == 1, f"{RULE}: channel {channel.name!r} needs exactly one image job"
        found.append(jobs[0] | {"platforms": channel.option("platforms")})
    return found


def _step(job: dict[str, Any], text: str) -> int:
    return next(i for i, s in enumerate(job["steps"]) if text in s.get("run", ""))


def test_the_arch_variant_is_published_when_it_is_built() -> None:
    """ADR-0019: the Arch Linux variant is published beside the Debian one (8.h)."""
    if not (REPO / ARCH_DOCKERFILE).is_file():
        return
    variants = [c for c in REGISTRY.channels if c.ecosystem == "oci-image"]
    arch = [c for c in variants if c.definition[0] == ARCH_DOCKERFILE]
    assert len(arch) == 1, f"{RULE}: {ARCH_DOCKERFILE} is built but no channel publishes it"
    suffixes = [c.option("tag_suffix") for c in variants]
    assert len(set(suffixes)) == len(suffixes), f"{RULE}: two variants share a tag"


def test_the_release_publishes_the_runnable_image() -> None:
    for job in _image_jobs():
        assert {"build", "pypi"} <= set(job["needs"]), f"{RULE}: no image without its index entry"
        assert job["if"] == "github.ref == 'refs/heads/main'", f"{RULE}: published off main"
        assert job["permissions"] == {"contents": "read", "packages": "write"}, RULE
        push = next(s for s in job["steps"] if s.get("id") == "push")["with"]
        assert push["platforms"] == job["platforms"], RULE
        assert push["push"] is True, RULE
        assert push["tags"].split(":", 1)[1].startswith("sha-"), f"{RULE}: tagged before tested"
        assert "\n" not in push["tags"].strip(), f"{RULE}: tagged before tested"


def test_the_release_runs_every_image_contract_ci_runs() -> None:
    for job in _image_jobs():
        ci = _ci_contracts(job["env"]["DOCKERFILE"])
        assert ci, f"{RULE}: ci.yml has no contract step to copy"
        assert _contract_steps(job) == ci, f"{RULE}: the release contracts differ from ci.yml"


def test_release_tags_follow_the_contracts() -> None:
    for job in _image_jobs():
        tag = _step(job, "imagetools create")
        last = max(i for i, s in enumerate(job["steps"]) if s.get("name", "").startswith(CONTRACT))
        assert last < tag, f"{RULE}: tagged before tested"
        if "linux/arm64" in job["platforms"]:
            assert _step(job, "--platform linux/arm64") < tag, f"{RULE}: tagged before tested"
        run = job["steps"][tag]["run"]
        for name in ("${VERSION}", "main", "latest"):
            assert f'"${{IMAGE}}:{name}${{TAG_SUFFIX}}"' in run, f"{RULE}: no {name} tag"


def test_each_variant_keeps_its_own_tag_and_build_cache() -> None:
    """A shared `sha-` tag or cache scope would let one variant overwrite the other."""
    pushes = [next(s for s in j["steps"] if s.get("id") == "push")["with"] for j in _image_jobs()]
    for key in ("cache-from", "cache-to"):
        scopes = [re.findall(r"scope=([^,]+)", p[key]) for p in pushes]
        assert len({tuple(s) for s in scopes}) == len(scopes), f"{RULE}: shared {key} scope"
    assert all("${{ env.TAG_SUFFIX }}" in p["tags"] for p in pushes), RULE


def test_the_image_names_the_governance_and_what_it_leaves_out() -> None:
    for job in _image_jobs():
        push = next(s for s in job["steps"] if s.get("id") == "push")["with"]
        assert REGISTRY.governance_url in push["labels"], "sub-doctrine 7.b"
        assert "does not include" in push["annotations"], "sub-doctrine 2.b"


def test_every_run_block_of_the_image_job_is_valid_bash() -> None:
    for job in _image_jobs():
        for step in job["steps"]:
            if "run" in step:
                checked = subprocess.run(["bash", "-n"], input=step["run"], text=True, check=False)
                assert checked.returncode == 0, f"{RULE}: bad bash in {step.get('name')!r}"
