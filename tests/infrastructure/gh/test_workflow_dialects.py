# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The managed workflow set per forge (vibey-gh ADR-0006, #1578).

The drift test here is the Forgejo half of the one this repository's CI runs on its own GitHub
copies: it installs into a repository that declares Forgejo and checks what was written.
"""

from __future__ import annotations

import dataclasses
import re
import subprocess
from pathlib import Path

import pytest

from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.workflow_dialect import WorkflowDialect
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.workflow_dialects_interface import (
    WorkflowDialectsInterface,
)
from vibey.infrastructure.gh.services.platform_config import PlatformConfig
from vibey.infrastructure.gh.services.workflow_dialects import WorkflowDialects

EVERY = sorted(path.name for path in Action.WORKFLOWS.glob("*.yml"))
PORTED = sorted(WorkflowDialects.FORGEJO_PORTED)


def _config(root: Path, platform: str, managed: str = "") -> GhConfig:
    subprocess.run(["git", "init", "-q", "."], cwd=root, check=True, capture_output=True)
    (root / ".vibey-gh.toml").write_text(platform + managed)
    return InfrastructureGhConfig.load_config(root)


@pytest.fixture
def forgejo(tmp_path: Path) -> GhConfig:
    return _config(tmp_path, '[platform]\nkind = "forgejo"\ntoken_env = "FORGE_TOKEN"\n')


def _problems(cfg: GhConfig) -> list[str]:
    return Action.installed(cfg, local=False)[1]


def test_every_template_is_classified_for_forgejo_exactly_once() -> None:
    ported, waived = WorkflowDialects.FORGEJO_PORTED, set(WorkflowDialects.FORGEJO_WAIVED)

    assert not ported & waived
    assert sorted(ported | waived) == EVERY


@pytest.mark.parametrize("name", PORTED)
def test_a_ported_rendering_needs_nothing_from_github(name: str, forgejo: GhConfig) -> None:
    rendered = Action.render_workflow(Action.WORKFLOWS / name, forgejo)
    body = "\n".join(line for line in rendered.splitlines() if not line.lstrip().startswith("#"))

    assert "__VIBEY_GH_" not in body
    assert "github.com" not in body
    assert "workflow_run" not in body
    assert "GH_TOKEN" not in body
    assert not re.search(r"(?m)^\s*(?:.*\$\()?gh (api|pr|issue|release|repo|run|label) ", body)
    used = {match.split("@")[0] for match in re.findall(r"uses:\s*(\S+)", body)}
    assert used <= {"actions/checkout", "actions/setup-python"}


def test_a_forge_call_reads_the_token_variable_each_forge_names(
    tmp_path: Path, forgejo: GhConfig
) -> None:
    github = dataclasses.replace(forgejo, platform=PlatformConfig(kind="github", declared=True))
    source = Action.WORKFLOWS / "changelog.yml"

    there, here = (Action.render_workflow(source, cfg) for cfg in (forgejo, github))

    assert "          GH_TOKEN: ${{ github.token }}\n" in here
    assert there == here.replace("GH_TOKEN: ${{", "FORGE_TOKEN: ${{")


def test_without_a_token_variable_the_templates_that_call_the_forge_are_left_out(
    tmp_path: Path,
) -> None:
    cfg = _config(tmp_path, '[platform]\nkind = "forgejo"\n')
    Action.install(cfg, hooks_path=False)

    written = sorted(path.name for path in (cfg.root / ".forgejo/workflows").iterdir())
    assert written == sorted(set(PORTED) - WorkflowDialects.FORGEJO_NEEDS_TOKEN)
    assert (
        "changelog.yml is not installed on forgejo: it needs [platform] token_env to name "
        "the forge token's variable"
    ) in Action.forge_notices(cfg)
    assert WorkflowDialects.FORGEJO_NEEDS_TOKEN <= WorkflowDialects.FORGEJO_PORTED


def test_the_server_url_is_the_one_thing_the_dialects_render_differently(
    tmp_path: Path, forgejo: GhConfig
) -> None:
    github = dataclasses.replace(forgejo, platform=PlatformConfig(kind="github", declared=True))
    source = Action.WORKFLOWS / "provenance.yml"

    there, here = (Action.render_workflow(source, cfg) for cfg in (forgejo, github))

    assert '"https://github.com/${THIS_REPO}.git"' in here
    assert there == here.replace('"https://github.com/', '"${{ github.server_url }}/')


def test_install_writes_the_ported_set_to_the_forgejo_directory(forgejo: GhConfig) -> None:
    Action.install(forgejo, hooks_path=False)

    written = sorted(path.name for path in (forgejo.root / ".forgejo/workflows").iterdir())
    assert written == PORTED
    assert not (forgejo.root / ".github/workflows").exists()
    assert not (forgejo.root / ".github/dependabot.yml").exists()
    assert _problems(forgejo) == []


@pytest.mark.parametrize("name", PORTED)
def test_drift_in_a_forgejo_workflow_is_named(name: str, forgejo: GhConfig) -> None:
    Action.install(forgejo, hooks_path=False)
    target = forgejo.root / ".forgejo/workflows" / name

    target.write_text(target.read_text() + "# edited\n")
    assert _problems(forgejo) == [f".forgejo/workflows/{name} is out of date"]

    target.unlink()
    assert _problems(forgejo) == [f".forgejo/workflows/{name} is missing"]


def test_every_template_left_out_is_named_with_its_reason(forgejo: GhConfig) -> None:
    notices = Action.forge_notices(forgejo)

    assert [line.split()[0] for line in notices] == sorted(WorkflowDialects.FORGEJO_WAIVED)
    assert (
        "conventional-commits.yml is not installed on forgejo: it still calls the gh CLI" in notices
    )


def test_check_prints_what_the_forges_dialect_leaves_out(
    forgejo: GhConfig, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(forgejo.root)

    Cli.main(["check"])

    said = capsys.readouterr().err
    for notice in Action.forge_notices(forgejo):
        assert f"  notice: {notice}\n" in said


def test_a_repository_is_told_only_about_workflows_it_declared(tmp_path: Path) -> None:
    cfg = _config(
        tmp_path,
        '[platform]\nkind = "forgejo"\n',
        '[install]\nworkflows = ["skip-markers.yml", "codeql.yml"]\n',
    )

    assert [line.split()[0] for line in Action.forge_notices(cfg)] == ["codeql.yml"]


def test_a_copy_left_in_the_other_forges_directory_is_reported_not_removed(
    forgejo: GhConfig,
) -> None:
    Action.install(forgejo, hooks_path=False)
    stale = forgejo.root / ".github/workflows/skip-markers.yml"
    stale.parent.mkdir(parents=True)
    stale.write_text("name: stale\n")

    assert (
        ".github/workflows/skip-markers.yml is left over: this repository's workflows are in "
        ".forgejo/workflows"
    ) in Action.forge_notices(forgejo)
    assert _problems(forgejo) == []
    assert stale.is_file()


@pytest.mark.parametrize(
    "platform",
    [
        "",
        '[platform]\nkind = "github"\n',
        '[platform]\nkind = "gitlab"\n',
        '[platform]\nkind = "bitbucket"\n',
    ],
)
def test_every_other_repository_keeps_the_github_set(tmp_path: Path, platform: str) -> None:
    cfg = _config(tmp_path, platform)
    dialects: WorkflowDialectsInterface = WorkflowDialects()

    assert dialects.select(cfg) is WorkflowDialects.GITHUB
    assert dialects.others(dialects.select(cfg)) == (WorkflowDialects.FORGEJO,)
    assert [path.name for path in Action._managed_workflows(cfg)] == EVERY
    assert Action.forge_notices(cfg) == []


def test_a_template_in_neither_list_is_not_installed_and_says_so() -> None:
    dialects = WorkflowDialects()
    empty = WorkflowDialect("elsewhere", ".elsewhere", "", False, "", ported=frozenset())

    assert not dialects.installs(empty, "new.yml")
    assert dialects.waiver(empty, "new.yml") == "has not been ported yet"
