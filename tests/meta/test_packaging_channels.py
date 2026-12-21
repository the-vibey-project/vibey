# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The declared release channels hold to the tree (sub-doctrines 2.b and 7.b).

`packaging/channels.toml` is loaded through `vibey.infrastructure.gh.services.channels.Channels.channel_registry_loader()`, so
the format is checked once, by the family's own loader (10.e). This file checks the registry
against the tree: every definition exists (2.b: every packaging definition lives in the
repository as code), every published template carries the governance and says what the install
leaves out (7.b, 2.b), and nothing under `packaging/` is added that no channel publishes.

Each check is a predicate that returns the problems it finds. The real tree must give none;
a fixture then gives it a problem, because three of the checks have nothing to examine until a
channel declares templates, and a check that cannot fail proves nothing.

Module-level test functions rather than a class with an interface beside it (ADR-0016):
pytest collects `test_*` functions, and the rule is about production code.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

import yaml

from vibey.infrastructure.gh.services.channel_registry import ChannelRegistry
from vibey.infrastructure.gh.services.channels import Channels

REPO = Path(__file__).resolve().parents[2]
REGISTRY = REPO / "packaging" / "channels.toml"
GOVERNANCE = "https://the-vibey-project.github.io/vibey/main/governance/constitution/"
RULE_2B = "sub-doctrine 2.b: every packaging definition lives in the repository as code"
RULE_7B = "sub-doctrine 7.b: every package listing carries a direct path to the governance"


def _registry() -> ChannelRegistry:
    return Channels.channel_registry_loader().load(REGISTRY)


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _missing_definitions(registry: ChannelRegistry, root: Path) -> list[str]:
    return [
        f"channel {c.name!r}: {path}"
        for c in registry.channels
        for path in c.definition
        if not (root / path).exists()
    ]


def _templates_outside_definition(registry: ChannelRegistry, root: Path) -> list[str]:
    return [
        f"channel {c.name!r}: {template}"
        for c in registry.channels
        for _, template in c.files
        if not (root / template).is_file() or template not in c.definition
    ]


def _undeclared_packaging(registry: ChannelRegistry, root: Path) -> list[str]:
    declared = {path for c in registry.channels for path in c.definition}
    found = sorted(
        p.relative_to(root).as_posix()
        for p in (root / "packaging").rglob("*")
        if p.is_file() and p.name != "channels.toml"
    )
    return [f"{path} is published by no channel" for path in found if path not in declared]


def _unreal_jobs(registry: ChannelRegistry, root: Path) -> list[str]:
    problems: list[str] = []
    for c in registry.channels:
        if c.publisher != "workflow":
            continue
        workflow = root / c.workflow
        if not workflow.is_file():
            problems.append(f"channel {c.name!r}: workflow {c.workflow} does not exist")
            continue
        jobs = (yaml.safe_load(workflow.read_text(encoding="utf-8")) or {}).get("jobs", {})
        if c.job not in jobs:
            problems.append(f"channel {c.name!r}: {c.workflow} has no job {c.job!r}")
    return problems


def _undeclared_branches(registry: ChannelRegistry, allowed: set[str]) -> list[str]:
    return [
        f"channel {c.name!r}: branch {branch!r}"
        for c in registry.channels
        for branch in c.branches
        if branch not in allowed
    ]


def _ungoverned_templates(registry: ChannelRegistry, root: Path) -> list[str]:
    problems: list[str] = []
    for c in registry.channels:
        if not c.files:
            continue
        text = "\n".join((root / template).read_text(encoding="utf-8") for _, template in c.files)
        if "@GOVERNANCE_URL@" not in text and registry.governance_url not in text:
            problems.append(f"channel {c.name!r}: its templates do not carry the governance URL")
        if "@EXCLUDES@" not in text and c.excludes not in text:
            problems.append(f"channel {c.name!r}: its templates do not say what is not included")
    return problems


def _integration_and_release() -> set[str]:
    branches = _toml(REPO / ".vibey-gh.toml")["branches"]
    return {branches["integration"], branches["release"]}


def test_the_registry_loads_and_names_the_governance() -> None:
    registry = _registry()
    assert registry.governance_url == GOVERNANCE
    assert (REPO / registry.governance_path).exists(), (
        f"governance_path {registry.governance_path} is not in the tree ({RULE_7B})"
    )


def test_the_registry_is_this_repositorys() -> None:
    registry = _registry()
    source = _toml(REPO / "pyproject.toml")["project"]["urls"]["Source"]
    assert registry.repository == source.removeprefix("https://github.com/")
    prefix = _toml(REPO / ".vibey-gh.toml")["github_release"]["tag_prefix"]
    assert registry.release_tag == f"{prefix}{{version}}"


def test_every_definition_is_in_the_tree() -> None:
    problems = _missing_definitions(_registry(), REPO)
    assert not problems, f"{RULE_2B}: {problems}"


def test_every_template_is_part_of_its_definition() -> None:
    problems = _templates_outside_definition(_registry(), REPO)
    assert not problems, f"{RULE_2B}; a template is also listed in its definition: {problems}"


def test_every_file_under_packaging_is_declared() -> None:
    problems = _undeclared_packaging(_registry(), REPO)
    assert not problems, f"{RULE_2B}; nothing is added that is not published: {problems}"


def test_every_workflow_channel_names_a_real_job() -> None:
    problems = _unreal_jobs(_registry(), REPO)
    assert not problems, f"{RULE_2B}; a workflow channel is published by a real job: {problems}"


def test_every_channel_publishes_from_a_declared_branch() -> None:
    problems = _undeclared_branches(_registry(), _integration_and_release())
    assert not problems, f"{RULE_2B}; a channel publishes from integration or release: {problems}"


def test_every_published_template_carries_the_governance_and_what_is_not_included() -> None:
    problems = _ungoverned_templates(_registry(), REPO)
    assert not problems, f"{RULE_7B}; {RULE_2B} and what it leaves out: {problems}"


def _fixture(tmp_path: Path, *, channel: str) -> tuple[ChannelRegistry, Path]:
    """A registry in `tmp_path` with one channel, and `tmp_path` as the tree it is held to."""
    (tmp_path / "packaging").mkdir()
    head = (
        'schema = 1\nrepository = "acme/tool"\ngovernance_url = "https://acme.example/g/"\n'
        'governance_path = "G.md"\nrelease_tag = "v{version}"\n'
        'release_url = "https://acme.example/{version}"\ncommitter_name = "bot"\n'
        'committer_email = "bot@acme.example"\n'
    )
    base = (
        '[[channel]]\nname = "c"\necosystem = "e"\nenabled = true\nexcludes = "Not the CLIs."\n'
        'probe_reason = "none"\n'
    )
    path = tmp_path / "packaging" / "channels.toml"
    path.write_text(head + base + channel, encoding="utf-8")
    return Channels.channel_registry_loader().load(path), tmp_path


IN_TREE = 'publisher = "in-tree"\nbranches = ["main"]\n'


def test_a_definition_that_is_not_in_the_tree_is_found(tmp_path: Path) -> None:
    registry, root = _fixture(tmp_path, channel=IN_TREE + 'definition = ["gone.txt"]\n')
    assert _missing_definitions(registry, root) == ["channel 'c': gone.txt"]
    (root / "gone.txt").write_text("x", encoding="utf-8")
    assert _missing_definitions(registry, root) == []


def test_a_template_outside_its_definition_is_found(tmp_path: Path) -> None:
    channel = (
        'publisher = "git-push"\nbranches = ["main"]\nremote = "r"\n'
        'files = { "out" = "packaging/t" }\ndefinition = ["other"]\n'
    )
    registry, root = _fixture(tmp_path, channel=channel)
    assert _templates_outside_definition(registry, root) == ["channel 'c': packaging/t"]
    (root / "packaging" / "t").write_text("x", encoding="utf-8")
    assert _templates_outside_definition(registry, root) == ["channel 'c': packaging/t"]
    listed = tmp_path / "listed"
    listed.mkdir()
    registry, root = _fixture(listed, channel=channel.replace('["other"]', '["packaging/t"]'))
    (root / "packaging" / "t").write_text("x", encoding="utf-8")
    assert _templates_outside_definition(registry, root) == []


def test_a_file_under_packaging_that_no_channel_publishes_is_found(tmp_path: Path) -> None:
    registry, root = _fixture(tmp_path, channel=IN_TREE + 'definition = ["packaging/kept"]\n')
    (root / "packaging" / "orphan.txt").write_text("", encoding="utf-8")
    (root / "packaging" / "kept").write_text("", encoding="utf-8")
    assert _undeclared_packaging(registry, root) == [
        "packaging/orphan.txt is published by no channel"
    ]


def test_a_workflow_channel_with_a_missing_job_or_file_is_found(tmp_path: Path) -> None:
    channel = (
        'publisher = "workflow"\nbranches = ["main"]\ndefinition = ["w.yml"]\n'
        'workflow = "w.yml"\njob = "nope"\n'
    )
    registry, root = _fixture(tmp_path, channel=channel)
    assert _unreal_jobs(registry, root) == ["channel 'c': workflow w.yml does not exist"]
    (root / "w.yml").write_text("jobs:\n  real: {}\n", encoding="utf-8")
    assert _unreal_jobs(registry, root) == ["channel 'c': w.yml has no job 'nope'"]


def test_a_branch_that_is_not_integration_or_release_is_found(tmp_path: Path) -> None:
    channel = 'publisher = "in-tree"\nbranches = ["trunk"]\ndefinition = ["d"]\n'
    registry, _ = _fixture(tmp_path, channel=channel)
    assert _undeclared_branches(registry, {"develop", "main"}) == ["channel 'c': branch 'trunk'"]
    assert _undeclared_branches(registry, {"trunk"}) == []


def test_a_template_without_the_governance_or_the_excludes_is_found(tmp_path: Path) -> None:
    channel = (
        'publisher = "git-push"\nbranches = ["main"]\nremote = "r"\n'
        'files = { "out" = "packaging/t" }\ndefinition = ["packaging/t"]\n'
    )
    registry, root = _fixture(tmp_path, channel=channel)
    template = root / "packaging" / "t"
    template.write_text("nothing here\n", encoding="utf-8")
    assert _ungoverned_templates(registry, root) == [
        "channel 'c': its templates do not carry the governance URL",
        "channel 'c': its templates do not say what is not included",
    ]
    template.write_text("@GOVERNANCE_URL@ and Not the CLIs.\n", encoding="utf-8")
    assert _ungoverned_templates(registry, root) == []
