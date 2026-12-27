# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The paths the happy-path tests do not reach: refusals, re-runs, and drift.

Where the module shells out, these tests give it a real thing to shell out to — a fake
`gh` on PATH, a real bare repository over file:// — rather than a mocked `subprocess.run`.
A mock cannot tell you that the argument order is wrong.
"""

from __future__ import annotations

import inspect
import json
import os
import stat
import subprocess
from pathlib import Path

import pytest

from tests.fakes.gh_cli import StandIn
from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
from vibey.infrastructure.gh.models.realign_config import RealignConfig
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.pr_automation import PrAutomation
from vibey.infrastructure.gh.services.realign import Realign
from vibey.infrastructure.gh.services.report import Report
from vibey.infrastructure.gh.services.verdict import Verdict
from vibey.infrastructure.gh.services.versioning import Versioning
from vibey.infrastructure.gh.services.workflow_dialects import WorkflowDialects


def git(cwd: Path, *a: str) -> str:
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True, text=True, check=True)
    return r.stdout


def init(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    git(path, "init", "-q", "-b", "main", ".")
    git(path, "config", "user.email", "t@example.com")
    git(path, "config", "user.name", "t")


# ---------------------------------------------------------------- install


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    init(tmp_path)
    return tmp_path


def outcomes(actions) -> dict[str, str]:
    return {a.hook: a.outcome for a in actions}


@pytest.mark.parametrize(
    "value",
    ["/abs/path", "../escape", "src/../../escape", "~/somewhere", "", "   "],
)
def test_install_self_source_refuses_anything_that_escapes_the_repository(value, tmp_path):
    """This value decides what a workflow installs and a hook executes.

    Rejected rather than normalised: "probably fine after cleanup" is not a standard a
    path with those consequences gets held to.
    """
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".vibey-gh.toml").write_text(f'[install]\nself_source = "{value}"\n')
    with pytest.raises(ValueError, match="self_source"):
        InfrastructureGhConfig.load_config(tmp_path)


def test_install_self_source_defaults_to_the_repository_root(tmp_path):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".vibey-gh.toml").write_text("[install]\n")
    assert InfrastructureGhConfig.load_config(tmp_path).self_source == "."


def test_install_self_source_normalises_a_relative_subtree(tmp_path):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".vibey-gh.toml").write_text(
        '[install]\nself_source = "src/vibey/infrastructure/gh/"\n'
    )
    assert InfrastructureGhConfig.load_config(tmp_path).self_source == "src/vibey/infrastructure/gh"


def test_install_self_source_rejects_a_non_string(tmp_path):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".vibey-gh.toml").write_text("[install]\nself_source = 3\n")
    with pytest.raises(ValueError, match="self_source"):
        InfrastructureGhConfig.load_config(tmp_path)


def test_a_project_inside_a_repository_loads_its_own_configuration(tmp_path):
    """A monorepo tenant is a project; the repository root belongs to something else.

    `src/vibey/infrastructure/gh` has its own distribution, version line and fingerprint globs
    inside a repository whose root config describes the conductor. Walking past it to
    `.git` loaded the wrong file silently, and every path in it then resolved against the
    wrong tree -- which is how vibey-gh's own documentation-contract test started
    asserting against vibey's configuration.
    """
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".git").mkdir()
    (tmp_path / ".vibey-gh.toml").write_text('[fingerprint]\nsources = ["outer/*.py"]\n')
    tenant = tmp_path / "src" / "tools" / "inner"
    tenant.mkdir(parents=True)
    (tenant / ".vibey-gh.toml").write_text('[fingerprint]\nsources = ["inner/*.py"]\n')
    deep = tenant / "pkg"
    deep.mkdir()

    assert InfrastructureGhConfig.find_root(tenant) == tenant
    assert InfrastructureGhConfig.find_root(deep) == tenant
    assert InfrastructureGhConfig.load_config(tenant).sources == ("inner/*.py",)

    # A directory with no config of its own still resolves to the repository root.
    plain = tmp_path / "src" / "conductor"
    plain.mkdir(parents=True)
    assert InfrastructureGhConfig.find_root(plain) == tmp_path
    assert InfrastructureGhConfig.load_config(plain).sources == ("outer/*.py",)


def test_a_repository_with_no_configuration_anywhere_still_resolves_to_git(tmp_path):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".git").mkdir()
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    assert InfrastructureGhConfig.find_root(nested) == tmp_path


def test_find_root_falls_back_to_the_starting_directory(tmp_path):
    """Neither a config nor a .git anywhere above: the caller's directory is the answer."""
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    assert InfrastructureGhConfig.find_root(tmp_path) == tmp_path.resolve()


def test_installing_twice_reports_everything_unchanged(repo):
    cfg = GhConfig(root=repo)
    Action.install(cfg)
    second = outcomes(Action.install(cfg))
    assert set(second.values()) == {"unchanged"}
    assert Action.installed(cfg) == (True, [])


def test_an_outdated_vibey_hook_is_replaced_not_chained(repo):
    cfg = GhConfig(root=repo)
    Action.install(cfg)
    hook = repo / Action.HOOKS_DIR / "pre-push"
    hook.write_text(hook.read_text() + "\n# stale vibey-gh copy\n")
    (repo / WorkflowDialects.GITHUB.directory / "provenance.yml").write_text("stale\n")
    release_asset = repo / Action.RELEASE_ASSETS_DIR / "vibey.css"
    release_asset.write_text("stale\n")

    ok, problems = Action.installed(cfg)
    assert not ok
    assert any("pre-push is out of date" in p for p in problems)
    assert any("provenance.yml is out of date" in p for p in problems)
    assert any("vibey.css is out of date" in p for p in problems)

    assert outcomes(Action.install(cfg))["pre-push"] == "updated"
    assert not (repo / Action.HOOKS_DIR / "pre-push.local").exists()
    assert Action.installed(cfg) == (True, [])


def test_a_foreign_hook_is_preserved_and_chained(repo):
    cfg = GhConfig(root=repo)
    hooks = repo / Action.HOOKS_DIR
    hooks.mkdir()
    (hooks / "pre-push").write_text("#!/bin/sh\necho someone elses check\n")

    assert outcomes(Action.install(cfg))["pre-push"] == "chained"
    local = hooks / "pre-push.local"
    assert "someone elses check" in local.read_text()
    assert local.stat().st_mode & stat.S_IXUSR


def test_a_foreign_hook_with_an_existing_local_chain_is_replaced(repo):
    hooks = repo / Action.HOOKS_DIR
    hooks.mkdir()
    (hooks / "pre-push").write_text("#!/bin/sh\necho foreign\n")
    local = hooks / "pre-push.local"
    local.write_text("#!/bin/sh\necho preserved\n")

    Action.install(GhConfig(root=repo))

    assert "vibey-gh" in (hooks / "pre-push").read_text()
    assert "preserved" in local.read_text()


def test_missing_hooks_and_workflows_are_both_reported(repo):
    ok, problems = Action.installed(GhConfig(root=repo), local=True)
    assert not ok
    assert any("commit-msg is missing" in p for p in problems)
    assert any("provenance.yml is missing" in p for p in problems)
    assert any("core.hooksPath" in p for p in problems)


def test_install_can_leave_core_hookspath_alone(repo):
    Action.install(GhConfig(root=repo), hooks_path=False)
    got = subprocess.run(
        ["git", "config", "--get", "core.hooksPath"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )
    assert got.stdout.strip() == ""


def test_release_assets_are_found_inside_an_installed_wheel(repo, tmp_path):
    packaged = tmp_path / "installed-package" / "templates" / "release"
    packaged.mkdir(parents=True)
    (packaged / "vibey.css").write_text("theme")
    (packaged / "channel.js").write_text("provenance")
    (packaged / "math.js").write_text("latex")
    (packaged / "analytics.js").write_text("analytics")
    (packaged / "consent.js").write_text("consent")
    wheel = type("Installed", (Action,), {"PACKAGED_RELEASE_ASSETS": packaged})

    assert wheel._release_assets(GhConfig(root=repo)) == [
        (packaged / "vibey.css", "vibey.css"),
        (packaged / "channel.js", "channel.js"),
        (packaged / "math.js", "math.js"),
        (packaged / "analytics.js", "analytics.js"),
        (packaged / "consent.js", "consent.js"),
    ]


# ---------------------------------------------------------------- fingerprints


def test_an_unreadable_rev_range_is_an_error_not_a_silent_pass(repo):
    with pytest.raises(RuntimeError, match="cannot read no-such-ref"):
        Report.commits_missing_trailer("no-such-ref..HEAD", GhConfig(root=repo))


# ---------------------------------------------------------------- versioning


def cfg_with_versions(root: Path, *files: str) -> GhConfig:
    return GhConfig(
        root=root, version_files=files, content_paths=("content/",), code_paths=("src/",)
    )


def test_read_version_skips_absent_files_and_reads_json_metadata(tmp_path):
    (tmp_path / "m.json").write_text(json.dumps({"metadata": {"version": "3.4.5"}}))
    cfg = cfg_with_versions(tmp_path, "gone.py", "m.json")
    assert Versioning.read_version(cfg) == "3.4.5"


def test_read_version_accepts_a_flat_json_version(tmp_path):
    (tmp_path / "m.json").write_text(json.dumps({"version": "9.0.1"}))
    assert Versioning.read_version(cfg_with_versions(tmp_path, "m.json")) == "9.0.1"


def test_json_without_version_falls_through_to_next_file(tmp_path):
    (tmp_path / "empty.json").write_text("{}")
    (tmp_path / "v.py").write_text('__version__ = "4.5.6"\n')
    assert Versioning.read_version(cfg_with_versions(tmp_path, "empty.json", "v.py")) == "4.5.6"


def test_read_version_raises_when_no_file_carries_one(tmp_path):
    (tmp_path / "v.py").write_text("# nothing here\n")
    with pytest.raises(RuntimeError, match="no version found"):
        Versioning.read_version(cfg_with_versions(tmp_path, "v.py", "absent.json"))


def test_git_failures_surface_as_runtime_errors(repo):
    with pytest.raises(RuntimeError, match="git diff"):
        Versioning._git(GhConfig(root=repo), "diff", "--name-only", "nope", "HEAD")


def test_decide_refuses_to_guess_when_the_ref_has_no_version(repo):
    (repo / "v.py").write_text('__version__ = "1.0.0"\n')
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "no version file tracked yet")
    cfg = cfg_with_versions(repo, "absent.py")
    new, why = Versioning.decide(cfg, "HEAD")
    assert new is None and "refusing to guess" in why


def test_read_version_at_walks_past_junk_to_the_file_that_has_one(repo):
    (repo / "broken.json").write_text("{not json")
    (repo / "empty.py").write_text("x = 1\n")
    (repo / "m.json").write_text(json.dumps({"metadata": {"version": "2.0.0"}}))
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")

    cfg = cfg_with_versions(repo, "absent.json", "broken.json", "empty.py", "m.json")
    assert Versioning.read_version_at(cfg, "HEAD") == "2.0.0"
    assert Versioning.read_version_at(cfg_with_versions(repo, "empty.py"), "HEAD") is None


def test_read_version_at_walks_past_json_without_version(repo):
    (repo / "empty.json").write_text("{}")
    (repo / "v.py").write_text('__version__ = "5.6.7"\n')
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    assert (
        Versioning.read_version_at(cfg_with_versions(repo, "empty.json", "v.py"), "HEAD") == "5.6.7"
    )


def test_apply_version_skips_absent_files_and_rejects_a_file_without_a_version(tmp_path):
    (tmp_path / "m.json").write_text(json.dumps({"version": "1.0.0"}))
    assert Versioning.apply_version(cfg_with_versions(tmp_path, "gone.py", "m.json"), "1.1.0") == [
        "m.json"
    ]
    assert json.loads((tmp_path / "m.json").read_text())["version"] == "1.1.0"

    (tmp_path / "v.py").write_text("# no version line\n")
    with pytest.raises(RuntimeError, match="expected one __version__ line"):
        Versioning.apply_version(cfg_with_versions(tmp_path, "v.py"), "1.1.0")


def test_dev_version_strips_non_digits_and_survives_a_digitless_build(tmp_path):
    (tmp_path / "v.py").write_text('__version__ = "1.2.3"\n')
    cfg = cfg_with_versions(tmp_path, "v.py")
    assert Versioning.dev_version(cfg, "run-42") == "1.2.3.dev42"
    assert Versioning.dev_version(cfg, "none") == "1.2.3.dev0"


# ---------------------------------------------------------------- merge train

STATE = f"pr view 5 --json {GitHubForge.CHANGE_REQUEST_FACT_FIELDS}"


def test_open_pull_requests_lists_then_views_each_one(fake_gh):
    cfg = GhConfig(root=Path.cwd(), integration_branch="develop")
    listing = "pr list --base develop --state open --json number --jq sort_by(.number)"
    fake_gh.script(
        {
            listing: {"out": json.dumps([{"number": 4}, {"number": 7}])},
            f"pr view 4 --json {GitHubForge.CHANGE_REQUEST_FACT_FIELDS}": {
                "out": json.dumps({"number": 4, "title": "four"})
            },
            f"pr view 7 --json {GitHubForge.CHANGE_REQUEST_FACT_FIELDS}": {
                "out": json.dumps({"number": 7, "title": "seven"})
            },
        },
    )
    assert [
        pr["title"] for pr in Verdict.open_pull_requests(cfg, forge=GitHubForge(root=Path.cwd()))
    ] == ["four", "seven"]


def test_an_empty_listing_yields_no_pull_requests(fake_gh):
    cfg = GhConfig(root=Path.cwd(), integration_branch="develop")
    fake_gh.script(
        {"pr list --base develop --state open --json number --jq sort_by(.number)": {"out": ""}},
    )
    assert Verdict.open_pull_requests(cfg, forge=GitHubForge(root=Path.cwd())) == []


def test_a_failing_gh_call_raises_with_its_stderr(fake_gh):
    cfg = GhConfig(root=Path.cwd(), integration_branch="develop")
    fake_gh.script({})
    with pytest.raises(RuntimeError, match="no scripted answer"):
        Verdict.open_pull_requests(cfg, forge=GitHubForge(root=Path.cwd()))


def test_merge_prefers_a_plain_merge(fake_gh):
    fake_gh.script(
        {
            "pr merge 5 --squash": {"code": 0},
            STATE: {"out": '{"state": "MERGED"}'},
        }
    )
    assert Verdict.merge(5, forge=GitHubForge(root=Path.cwd())) == (True, False, "")
    assert fake_gh.calls() == ["pr merge 5 --squash", STATE]


def test_merge_injects_a_squash_body_when_given_one(fake_gh):
    """The trailer rides in the squash body. A bot's pull request body never carries it,
    and without this the train manufactures the exact trailer-less commit the provenance
    check exists to refuse — five of which once blocked a promotion outright."""
    fake_gh.script(
        {
            "pr merge 5 --squash --body deps\n\nMade-With: x": {"code": 0},
            STATE: {"out": '{"state": "MERGED"}'},
        }
    )
    assert Verdict.merge(
        5, "squash", "deps\n\nMade-With: x", forge=GitHubForge(root=Path.cwd())
    ) == (True, False, "")
    assert fake_gh.calls()[0].startswith("pr merge 5 --squash --body")


def test_merge_never_injects_a_body_into_a_rebase(fake_gh):
    """A rebase preserves the branch's own commits; --body would be rejected by gh."""
    fake_gh.script(
        {
            "pr merge 5 --rebase": {"code": 0},
            STATE: {"out": '{"state": "MERGED"}'},
        }
    )
    assert Verdict.merge(5, "rebase", "ignored", forge=GitHubForge(root=Path.cwd())) == (
        True,
        False,
        "",
    )
    assert fake_gh.calls()[0] == "pr merge 5 --rebase"


def test_a_refused_merge_is_never_retried_with_admin_by_default(fake_gh):
    """ADR-0053 / 12.d: an unattended caller never routes around a gate. The refusal is
    reported in GitHub's own words and nothing bypasses the ruleset."""
    fake_gh.script({"pr merge 5 --rebase --admin": {"code": 0}})
    merged, bypassed, error = Verdict.merge(5, "rebase", forge=GitHubForge(root=Path.cwd()))
    assert (merged, bypassed) == (False, False)
    assert error  # GitHub's reason for the refusal, never empty
    assert not [c for c in fake_gh.calls() if c.endswith("--admin")]


def test_merge_falls_back_to_admin_only_when_a_human_asks(fake_gh):
    fake_gh.script(
        {
            "pr merge 5 --rebase --admin": {"code": 0},
            STATE: {"out": '{"state": "MERGED"}'},
        }
    )
    assert Verdict.merge(5, "rebase", admin_fallback=True, forge=GitHubForge(root=Path.cwd())) == (
        True,
        True,
        "",
    )
    assert fake_gh.calls()[-2].endswith("--admin")  # then the state read confirms it


def test_an_exit_zero_that_only_queued_the_merge_is_not_a_merge(fake_gh):
    """Observed 2026-10-01 on #1295 and #1298: with auto-merge allowed and the approval
    still missing, `gh pr merge` exits 0 having only ENABLED AUTO-MERGE. The train read
    that as merged, deleted the head branch, and GitHub closed both pull requests while
    the run reported "merged 1". A merge is what GitHub says happened, never an exit code
    (12.e: automation that reports success it did not observe)."""
    fake_gh.script({"pr merge 5 --squash": {"code": 0}, STATE: {"out": '{"state": "OPEN"}'}})
    merged, bypassed, error = Verdict.merge(5, forge=GitHubForge(root=Path.cwd()))
    assert (merged, bypassed) == (False, False)
    assert "OPEN" in error
    assert "auto-merge" in error


def test_a_merge_whose_state_cannot_be_read_is_not_a_merge(fake_gh):
    fake_gh.script({"pr merge 5 --squash": {"code": 0}})  # the state read fails
    merged, _bypassed, error = Verdict.merge(5, forge=GitHubForge(root=Path.cwd()))
    assert merged is False
    assert "could not confirm" in error


def test_an_admin_merge_is_confirmed_the_same_way(fake_gh):
    fake_gh.script(
        {
            "pr merge 5 --squash --admin": {"code": 0},
            STATE: {"out": '{"state": "OPEN"}'},
        }
    )
    merged, bypassed, _error = Verdict.merge(
        5, admin_fallback=True, forge=GitHubForge(root=Path.cwd())
    )
    assert (merged, bypassed) == (False, True)


def test_merge_reports_failure_when_even_admin_is_refused(fake_gh):
    """The third element is the diagnosis. Discarding it once turned a token-scope
    problem into an hour of ruleset archaeology: every failure read "the ruleset
    refused it" while the API was naming the actual cause the whole time."""
    fake_gh.script({})
    merged, bypassed, error = Verdict.merge(
        5, admin_fallback=True, forge=GitHubForge(root=Path.cwd())
    )
    assert (merged, bypassed) == (False, True)
    assert error  # the scripted stub's own refusal text, but never empty


@pytest.mark.parametrize(
    "pr,expected",
    [
        ({"headRefName": "fix/thing"}, True),
        ({"headRefName": "feature/thing"}, True),
        ({"headRefName": "develop"}, False),
        ({"headRefName": "main"}, False),
        ({"headRefName": "trunk"}, False),
        ({"headRefName": "stable"}, False),
        ({"headRefName": "fix/fork", "isCrossRepository": True}, False),
        ({}, False),
    ],
)
def test_only_same_repo_topic_branches_are_cleanup_candidates(pr, expected):
    cfg = GhConfig(root=Path.cwd(), integration_branch="trunk", release_branch="stable")
    assert Verdict.should_delete_head(pr, cfg) is expected


def test_topic_branch_cleanup_uses_the_exact_ref(fake_gh):
    fake_gh.script(
        {
            "repo view --json nameWithOwner": {"out": '{"nameWithOwner":"o/r"}'},
            "api repos/o/r/git/refs/heads/fix/thing --method DELETE": {},
        },
    )
    assert Verdict.delete_head_branch({"headRefName": "fix/thing"}) is True


def test_topic_branch_cleanup_reports_api_refusal(fake_gh):
    fake_gh.script(
        {"repo view --json nameWithOwner": {"out": '{"nameWithOwner":"o/r"}'}},
    )
    assert Verdict.delete_head_branch({"headRefName": "fix/thing"}) is False


# ---------------------------------------------------------------- realign


@pytest.fixture
def pair(tmp_path: Path) -> tuple[Path, Path]:
    """A bare origin plus a clone with `main` and `develop`, both at the same commit."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)

    work = tmp_path / "work"
    init(work)
    (work / "a.txt").write_text("one\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "one")
    git(work, "remote", "add", "origin", str(origin))
    git(work, "push", "-q", "origin", "main")
    git(work, "push", "-q", "origin", "main:develop")
    git(work, "fetch", "-q", "origin")
    return origin, work


def gh_cfg(root: Path) -> GhConfig:
    return GhConfig(root=root, integration_branch="develop", release_branch="main")


def test_realign_is_a_no_op_when_the_branches_are_the_same_commit(pair):
    _, work = pair
    changed, message = Realign.realign(gh_cfg(work))
    assert changed is False
    assert "already matches" in message


def test_realign_refuses_when_develop_has_content_main_does_not(pair):
    _origin, work = pair
    git(work, "checkout", "-qB", "develop", "origin/develop")
    (work / "b.txt").write_text("extra\n")
    git(work, "add", "-A")
    git(work, "commit", "-qm", "extra")
    git(work, "push", "-q", "origin", "develop")

    changed, message = Realign.realign(gh_cfg(work))
    assert changed is False
    assert "left untouched" in message
    assert git(work, "rev-parse", "origin/develop") != git(work, "rev-parse", "origin/main")


def test_realign_converges_identical_trees_onto_one_history(pair):
    _origin, work = pair
    # Rewrite develop as a different commit with the SAME tree — what a rebase-merge
    # leaves behind, and the only case realign exists to fix.
    git(work, "checkout", "-qB", "develop", "origin/develop")
    git(work, "commit", "-q", "--allow-empty", "-m", "rewritten copy")
    git(work, "push", "-q", "origin", "develop")
    git(work, "fetch", "-q", "origin")
    assert git(work, "rev-parse", "origin/develop") != git(work, "rev-parse", "origin/main")

    # This test is about the history converging. Reconciling the open branches reaches the
    # forge, and `realign` has no seam for one, so it is switched off here rather than left
    # to open a connection from a test (test_reconcile.py covers the reconcile step itself).
    config = GhConfig(
        root=work,
        integration_branch="develop",
        release_branch="main",
        realign=RealignConfig(reconcile_branches=False),
    )
    changed, message = Realign.realign(config)
    assert changed is True
    assert "histories converged" in message
    git(work, "fetch", "-q", "origin")
    assert git(work, "rev-parse", "origin/develop") == git(work, "rev-parse", "origin/main")


def test_a_refused_push_is_raised_with_the_manual_command(pair):
    origin, work = pair
    git(work, "checkout", "-qB", "develop", "origin/develop")
    git(work, "commit", "-q", "--allow-empty", "-m", "rewritten copy")
    git(work, "push", "-q", "origin", "develop")
    git(work, "fetch", "-q", "origin")

    # Only now: realign must get past the tree check and be refused at the push, which is
    # exactly how a branch ruleset refuses a token without the admin role.
    hooks = origin / "hooks"
    hooks.mkdir(exist_ok=True)
    (hooks / "pre-receive").write_text("#!/bin/sh\necho 'blocked by the ruleset' >&2\nexit 1\n")
    (hooks / "pre-receive").chmod(0o755)

    with pytest.raises(RuntimeError, match="could not realign develop") as raised:
        Realign.realign(gh_cfg(work))
    assert "blocked by the ruleset" in str(raised.value)
    assert "git push --force-with-lease origin main:develop" in str(raised.value)


# ---------------------------------------------------------------- TOML versions


PYPROJECT = """[build-system]
requires = ["hatchling"]

[project]
name = "demo"
version = "1.2.3"
description = "x"

[tool.poetry]
version = "9.9.9"
"""


def test_a_toml_version_is_read_from_the_project_table(tmp_path):
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    cfg = cfg_with_versions(tmp_path, "pyproject.toml")
    assert Versioning.read_version(cfg) == "1.2.3"


def test_a_toml_without_a_project_version_is_skipped(tmp_path):
    (tmp_path / "a.toml").write_text('[tool.other]\nversion = "9.9.9"\n')
    (tmp_path / "v.py").write_text('__version__ = "2.0.0"\n')
    cfg = cfg_with_versions(tmp_path, "a.toml", "v.py")
    assert Versioning.read_version(cfg) == "2.0.0"


def test_a_toml_that_does_not_parse_is_skipped(tmp_path):
    (tmp_path / "broken.toml").write_text("[project\nname = ")
    (tmp_path / "v.py").write_text('__version__ = "2.0.0"\n')
    cfg = cfg_with_versions(tmp_path, "broken.toml", "v.py")
    assert Versioning.read_version(cfg) == "2.0.0"


def test_a_toml_version_is_read_at_a_git_ref(repo):
    (repo / "pyproject.toml").write_text(PYPROJECT)
    (repo / "broken.toml").write_text("[project\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")

    cfg = cfg_with_versions(repo, "broken.toml", "pyproject.toml")
    assert Versioning.read_version_at(cfg, "HEAD") == "1.2.3"


def test_bumping_a_toml_touches_only_the_project_table(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text(PYPROJECT)
    cfg = cfg_with_versions(tmp_path, "pyproject.toml")

    assert Versioning.apply_version(cfg, "1.3.0") == ["pyproject.toml"]
    patched = path.read_text()
    assert 'version = "1.3.0"' in patched
    assert 'version = "9.9.9"' in patched  # [tool.poetry] left alone
    assert Versioning.read_version(cfg) == "1.3.0"


@pytest.fixture
def fake_uv(tmp_path: Path, monkeypatch) -> Path:
    """A `uv` on PATH that records its argv and writes the lockfile itself.

    Real `uv lock` resolves against an index, so the re-lock's success path used to be
    reachable only with a network -- and a 100% branch floor that needs a network is not
    a floor. This drives the same `subprocess.run` for real, argv, cwd and exit code
    included, without leaving the machine. A fake binary rather than a monkeypatched
    `subprocess.run` on purpose: a mock cannot tell you the command line is wrong.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text(f"""#!/usr/bin/env python3
import pathlib, sys
here = pathlib.Path({str(bin_dir)!r})
with (here / "calls.txt").open("a") as fh:
    fh.write(" ".join(sys.argv[1:]) + "\\n")
(here / "cwd.txt").write_text(str(pathlib.Path.cwd()))
pathlib.Path("uv.lock").write_text('version = "1.3.0"\\n')
""")
    uv.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return bin_dir


def test_bumping_a_toml_relocks_uv_when_a_lockfile_is_present(tmp_path, fake_uv):
    """A uv.lock pins its own project's version (editable-installed, so it is
    self-referencing) -- leave it stale and `uv lock --check` fails on this
    commit and only this commit, which is exactly the one promotion just
    produced. Reproduced live: vibey's own 0.5.0 and 0.6.0 releases both
    shipped a uv.lock still reading the prior version.

    Run against a fake `uv` so it holds offline: this is the only reader of the branch
    that records the re-locked file, and the package's floor has to be reachable without
    an index. What the fake cannot prove -- that the real resolver still behaves this way
    -- is what the `network` test below is for."""
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "1.2.3"\n')
    (tmp_path / "uv.lock").write_text("stale\n")
    cfg = cfg_with_versions(tmp_path, "pyproject.toml")

    assert Versioning.apply_version(cfg, "1.3.0") == ["pyproject.toml", "uv.lock"]
    assert (fake_uv / "calls.txt").read_text().splitlines() == ["lock"]
    assert Path((fake_uv / "cwd.txt").read_text()).resolve() == tmp_path.resolve()
    assert (tmp_path / "uv.lock").read_text() == 'version = "1.3.0"\n'


@pytest.mark.network
def test_a_real_uv_lock_rewrites_the_pinned_version(tmp_path):
    """The one test here that drives a genuine `uv lock`, which resolves against an index.

    Marked `network`, so it is skipped unless VIBEY_GH_NETWORK_TESTS=1: everything it
    covers is covered offline above, and skipping it costs no coverage. It stays because
    only a real resolver proves the command this tool invokes still does what the rest of
    the suite assumes."""
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nname = "demo"\nversion = "1.2.3"\nrequires-python = ">=3.12"\n')
    subprocess.run(["uv", "lock"], cwd=tmp_path, check=True, capture_output=True)
    stale_lock = (tmp_path / "uv.lock").read_text()
    assert "1.2.3" in stale_lock

    cfg = cfg_with_versions(tmp_path, "pyproject.toml")
    written = Versioning.apply_version(cfg, "1.3.0")

    assert written == ["pyproject.toml", "uv.lock"]
    fresh_lock = (tmp_path / "uv.lock").read_text()
    assert "1.3.0" in fresh_lock
    assert fresh_lock != stale_lock


def test_bumping_a_toml_without_a_lockfile_does_not_invent_one(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nname = "demo"\nversion = "1.2.3"\n')
    cfg = cfg_with_versions(tmp_path, "pyproject.toml")

    assert Versioning.apply_version(cfg, "1.3.0") == ["pyproject.toml"]
    assert not (tmp_path / "uv.lock").exists()


def test_a_relock_failure_surfaces_as_a_runtime_error(tmp_path, monkeypatch):
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nname = "demo"\nversion = "1.2.3"\n')
    (tmp_path / "uv.lock").write_text("stale")
    cfg = cfg_with_versions(tmp_path, "pyproject.toml")

    bin_dir = tmp_path / "fake-bin"
    bin_dir.mkdir()
    uv = bin_dir / "uv"
    uv.write_text('#!/bin/sh\n[ "$*" = lock ] && echo boom >&2\nexit 1\n', encoding="utf-8")
    uv.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    with pytest.raises(RuntimeError, match="uv lock: boom"):
        Versioning.apply_version(cfg, "1.3.0")


def test_bumping_a_toml_whose_project_table_is_last(tmp_path):
    path = tmp_path / "pyproject.toml"
    path.write_text('[project]\nname = "demo"\nversion = "1.2.3"\n')
    cfg = cfg_with_versions(tmp_path, "pyproject.toml")
    Versioning.apply_version(cfg, "1.3.0")
    assert Versioning.read_version(cfg) == "1.3.0"


def test_a_toml_with_no_project_table_cannot_be_bumped(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[tool.black]\nline-length = 100\n")
    cfg = cfg_with_versions(tmp_path, "pyproject.toml")
    with pytest.raises(RuntimeError, match="no \\[project\\] table"):
        Versioning.apply_version(cfg, "1.3.0")


def test_a_project_table_carrying_no_version_cannot_be_bumped(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\n\n[tool.x]\n')
    cfg = cfg_with_versions(tmp_path, "pyproject.toml")
    with pytest.raises(RuntimeError, match="expected one \\[project\\] version"):
        Versioning.apply_version(cfg, "1.3.0")


# ---------------------------------------------------------------- managed workflows


def test_by_default_every_bundled_workflow_is_managed(repo):
    cfg = GhConfig(root=repo)
    names = {a.hook for a in Action.install(cfg)}
    assert ".github/workflows/provenance.yml" in names
    assert ".github/workflows/merge-train.yml" in names
    assert Action.installed(cfg) == (True, [])


def test_a_repository_can_take_the_hooks_without_the_workflows(repo):
    """The case that matters: a repo whose own workflows already do more.

    Without this, `check` fails forever on workflows the repository deliberately does not
    want — and a check that cannot pass is a check people route around.
    """
    cfg = GhConfig(root=repo, managed_workflows=())
    actions = Action.install(cfg)

    # The hooks and the append-only merge rule are install-level concerns that do not
    # depend on any workflow, so they arrive even when no workflow is wanted.
    assert {a.hook for a in actions} == {"commit-msg", "pre-push", ".gitattributes"}
    assert not (repo / ".github/workflows/provenance.yml").exists()
    assert Action.installed(cfg) == (True, [])


def test_a_repository_can_take_just_one_of_them(repo):
    cfg = GhConfig(root=repo, managed_workflows=("provenance.yml",))
    Action.install(cfg)

    assert (repo / ".github/workflows/provenance.yml").exists()
    assert not (repo / ".github/workflows/merge-train.yml").exists()
    assert Action.installed(cfg) == (True, [])


def test_an_unmanaged_workflow_that_drifts_is_not_reported(repo):
    """It is the repository's file, not ours; saying otherwise would be noise."""
    full = GhConfig(root=repo)
    Action.install(full)
    (repo / ".github/workflows/merge-train.yml").write_text("name: mine now\n")

    assert Action.installed(full)[0] is False  # managed: drift is reported
    hooks_only = GhConfig(root=repo, managed_workflows=("provenance.yml",))
    assert Action.installed(hooks_only) == (True, [])


def test_the_workflow_list_is_read_from_the_config_file(tmp_path):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".git").mkdir()
    (tmp_path / ".vibey-gh.toml").write_text('[install]\nworkflows = ["provenance.yml"]\n')
    assert InfrastructureGhConfig.load_config(tmp_path).managed_workflows == ("provenance.yml",)

    (tmp_path / ".vibey-gh.toml").write_text("[install]\nworkflows = []\n")
    assert InfrastructureGhConfig.load_config(tmp_path).managed_workflows == ()


def test_omitting_the_section_means_all_of_them(tmp_path):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".git").mkdir()
    (tmp_path / ".vibey-gh.toml").write_text("[branches]\nintegration = 'dev'\n")
    assert InfrastructureGhConfig.load_config(tmp_path).managed_workflows is None


# ---------------------------------------------------------------- pinned tooling version


def test_pin_version_defaults_to_false_and_is_read_from_config(tmp_path):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    assert GhConfig(root=tmp_path).pin_version is False

    (tmp_path / ".git").mkdir()
    (tmp_path / ".vibey-gh.toml").write_text("[install]\npin_version = true\n")
    assert InfrastructureGhConfig.load_config(tmp_path).pin_version is True


def test_pinning_the_tooling_version_is_a_visible_one_line_diff(repo):
    """Turning the key on, and a later release, both show up as one changed line."""
    from vibey.infrastructure.gh.services.action import Action

    # The repository that IS the fallback distribution: the only one whose released
    # version this tooling can know (ADR-0037 -- `vibey_gh` is a package inside it).
    (repo / "pyproject.toml").write_text(
        f'[project]\nname = "{Action.FALLBACK_DISTRIBUTION}"\nversion = "2.3.4"\n', encoding="utf-8"
    )

    floating = Action.render_workflow(Action.WORKFLOWS / "merge-train.yml", GhConfig(root=repo))
    assert Action.FALLBACK_INSTALL in floating
    assert f"{Action.FALLBACK_DISTRIBUTION}==" not in floating

    pinned = Action.render_workflow(
        Action.WORKFLOWS / "merge-train.yml", GhConfig(root=repo, pin_version=True)
    )
    assert f'python -m pip install --quiet "{Action.FALLBACK_DISTRIBUTION}==2.3.4"\n' in pinned
    assert Action.FALLBACK_INSTALL not in pinned
    # The self-hosting branch is untouched either way — it cannot pin to a published
    # release that may not exist yet.
    assert 'python -m pip install --quiet -e "$self"\n' in floating
    assert 'python -m pip install --quiet -e "$self"\n' in pinned


def test_no_rendered_workflow_runs_the_train_with_the_admin_fallback(repo):
    """The train runs unattended in CI; `--admin-fallback` is a person's per-run decision
    (ADR-0053, sub-doctrine 12.d), so no workflow this tool renders may pass it."""
    from vibey.infrastructure.gh.services.action import Action

    cfg = GhConfig(root=repo)
    rendered = {
        path.name: Action.render_workflow(path, cfg) for path in Action.WORKFLOWS.glob("*.yml")
    }
    assert "merge-train.yml" in rendered
    runs_train = [
        line
        for body in rendered.values()
        for line in body.splitlines()
        if "vibey-gh merge-train" in line
    ]
    assert runs_train
    assert not [line for line in runs_train if "--admin" in line]
    assert "--admin" not in rendered["merge-train.yml"]
    # The promotion too: it opens the pull request and leaves the merge to the train, and
    # never carries the bypass into an unattended run.
    runs_promote = [
        line
        for body in rendered.values()
        for line in body.splitlines()
        if "vibey-gh promote" in line and not line.lstrip().startswith("#")
    ]
    assert runs_promote
    assert not [line for line in runs_promote if "--admin" in line or "--wait" in line]


# ---------------------------------------------------------------- holding for review


def a_held_verdict(number: int = 7) -> Verdict:
    return Verdict(number, "their work", "outsider", "needs review", held_for_review=True)


def test_holding_labels_the_pull_request_and_mentions_the_owner(fake_gh):
    cfg = GhConfig(root=Path.cwd(), owner="theowner")
    fake_gh.script(
        {
            "pr edit 7 --add-label needs-human-review": {},
            "pr view 7 --json comments -q .comments[].body": {"out": "some unrelated comment\n"},
            # the comment body is long; the fake matches on the exact argv, so allow anything
        },
    )
    Verdict.hold_for_review(a_held_verdict(), cfg, forge=GitHubForge(root=Path.cwd()))

    joined = "\n".join(fake_gh.calls())
    assert "pr edit 7 --add-label needs-human-review" in joined
    assert "@theowner" in joined and "@outsider" in joined
    assert "awaiting your review" in joined


def test_a_missing_label_is_created_then_applied(fake_gh):
    cfg = GhConfig(root=Path.cwd(), owner="theowner")
    # No scripted answer for `pr edit`, so it fails — as it does when the label does not
    # exist in the repository yet.
    fake_gh.script({"pr view 7 --json comments -q .comments[].body": {"out": ""}})
    Verdict.hold_for_review(a_held_verdict(), cfg, forge=GitHubForge(root=Path.cwd()))

    made = [c for c in fake_gh.calls() if c.startswith("label create")]
    assert made and "needs-human-review" in made[0] and "D93F0B" in made[0]
    # and it retries the edit afterwards
    assert len([c for c in fake_gh.calls() if c.startswith("pr edit 7")]) == 2


def test_the_owner_is_mentioned_only_once(fake_gh):
    """Repeating it every week would train the owner to ignore it."""
    cfg = GhConfig(root=Path.cwd(), owner="theowner")
    fake_gh.script(
        {
            "pr edit 7 --add-label needs-human-review": {},
            "pr view 7 --json comments -q .comments[].body": {
                "out": "@theowner ... it is **awaiting your review** rather than merging\n"
            },
        },
    )
    Verdict.hold_for_review(a_held_verdict(), cfg, forge=GitHubForge(root=Path.cwd()))
    assert not [c for c in fake_gh.calls() if c.startswith("pr comment")]


def test_without_a_configured_owner_nobody_is_mentioned(fake_gh):
    cfg = GhConfig(root=Path.cwd(), owner="")
    fake_gh.script({"pr edit 7 --add-label needs-human-review": {}})
    Verdict.hold_for_review(a_held_verdict(), cfg, forge=GitHubForge(root=Path.cwd()))
    assert not [c for c in fake_gh.calls() if c.startswith("pr comment")]


def test_an_empty_label_skips_labelling_but_still_notifies(fake_gh):
    cfg = GhConfig(root=Path.cwd(), owner="theowner")
    fake_gh.script({"pr view 7 --json comments -q .comments[].body": {"out": ""}})
    Verdict.hold_for_review(a_held_verdict(), cfg, label="", forge=GitHubForge(root=Path.cwd()))

    assert not [c for c in fake_gh.calls() if c.startswith("pr edit")]
    assert [c for c in fake_gh.calls() if c.startswith("pr comment")]


def test_a_gh_that_cannot_read_the_comments_still_notifies(fake_gh):
    """Better a duplicate mention than a silent hold."""
    cfg = GhConfig(root=Path.cwd(), owner="theowner")
    fake_gh.script({"pr edit 7 --add-label needs-human-review": {}})
    Verdict.hold_for_review(a_held_verdict(), cfg, forge=GitHubForge(root=Path.cwd()))
    assert [c for c in fake_gh.calls() if c.startswith("pr comment")]


def test_the_trust_gate_marks_the_verdict_as_held():
    cfg = GhConfig(
        root=Path.cwd(),
        owner="theowner",
        trusted_authors=("theowner",),
        pr_automation=PrAutomationConfig(enabled=False),
    )
    outside = Verdict.judge({"number": 7, "title": "t", "author": {"login": "outsider"}}, cfg)
    assert outside.held_for_review is True


def _green(login: str, **extra) -> dict:
    """A pull request with nothing wrong with it but, possibly, its author."""
    return {
        "number": 1,
        "title": "t",
        "author": {"login": login},
        "statusCheckRollup": [
            {"name": "PR evaluate / gate", "status": "COMPLETED", "conclusion": "SUCCESS"},
            {"name": "PR review / gate", "status": "COMPLETED", "conclusion": "SUCCESS"},
        ],
        **extra,
    }


@pytest.mark.parametrize("automation", [True, False])
@pytest.mark.parametrize("review", ["", "APPROVED"])
@pytest.mark.parametrize("login", ["random-stranger", "app/dependabot", "dependabot[bot]"])
def test_a_stranger_is_held_for_a_human_merge_whatever_else_is_green(automation, review, login):
    """ADR-0053 / sub-doctrine 12.j: an unattended run admits no stranger.

    `[merge_train] trusted_authors` used to bind only when PR automation was off, so with
    it on -- as in this repository -- a stranger's pull request with both gates green was
    ready, and the one thing between it and the integration branch was a model's verdict.
    An approving review does not change it either: ADR-0049's delegated approver can give
    one, and the train must not land a stranger's change on a robot's say-so."""
    cfg = GhConfig(
        root=Path.cwd(),
        owner="theowner",
        trusted_authors=("theowner", "claude[bot]"),
        pr_automation=PrAutomationConfig(enabled=automation),
    )
    verdict = Verdict.judge(_green(login, reviewDecision=review), cfg)
    assert not verdict.ready
    assert verdict.held_for_review  # reportable, labelled, and the owner told once
    assert verdict.reason == (
        f"needs a human merge: author {login} is not in [merge_train] trusted_authors"
    )


def test_a_trusted_author_still_merges_on_green():
    cfg = GhConfig(root=Path.cwd(), owner="theowner", trusted_authors=("claude[bot]",))
    assert Verdict.judge(_green("theowner"), cfg).ready  # the owner is always trusted
    assert Verdict.judge(_green("app/claude"), cfg).ready  # either spelling of a bot


def test_the_external_repair_label_holds_even_a_trusted_author():
    """A replacement pull request mirrored from a fork carries a stranger's code under a
    trusted account's name; the label is what says so."""
    cfg = GhConfig(root=Path.cwd(), owner="theowner", trusted_authors=("theowner",))
    verdict = Verdict.judge(_green("theowner", labels=[PrAutomation.EXTERNAL_REPAIR_LABEL]), cfg)
    assert not verdict.ready and verdict.held_for_review
    assert verdict.reason == (
        f"needs a human merge: it carries the {PrAutomation.EXTERNAL_REPAIR_LABEL} label"
        " (outside code under a trusted account)"
    )


@pytest.mark.parametrize(
    "login,labels,cause",
    [
        ("outsider", [], "author outsider is not in [merge_train] trusted_authors"),
        (
            "theowner",
            [PrAutomation.EXTERNAL_REPAIR_LABEL],
            f"it carries the {PrAutomation.EXTERNAL_REPAIR_LABEL}",
        ),
    ],
)
@pytest.mark.parametrize(
    "gate", [None, "IN_PROGRESS", "FAILURE"], ids=["unreported", "pending", "red"]
)
def test_the_hold_applies_whatever_state_the_gates_are_in(login, labels, cause, gate):
    """Copilot on #1079: with PR automation on and its gates not yet green, the gate
    branch won first, so a stranger's pull request was not marked held -- no label, no
    notice -- until its gates passed. Whose code it is does not depend on them."""
    cfg = GhConfig(root=Path.cwd(), owner="theowner", trusted_authors=("theowner",))
    pr = {"number": 1, "title": "t", "author": {"login": login}, "labels": labels}
    if gate == "IN_PROGRESS":
        pr["statusCheckRollup"] = [
            {"name": "PR review / gate", "status": "IN_PROGRESS", "conclusion": None}
        ]
    elif gate == "FAILURE":
        pr["statusCheckRollup"] = [
            {"name": "PR review / gate", "status": "COMPLETED", "conclusion": "FAILURE"}
        ]
    verdict = Verdict.judge(pr, cfg)
    assert verdict.held_for_review
    assert verdict.reason.startswith(f"needs a human merge: {cause}")


def _notice(fake_gh, verdict: Verdict) -> str:
    fake_gh.script(
        {
            "pr edit 1 --add-label needs-human-review": {},
            "pr view 1 --json comments -q .comments[].body": {"out": ""},
        },
    )
    Verdict.hold_for_review(
        verdict, GhConfig(root=Path.cwd(), owner="theowner"), forge=GitHubForge(root=Path.cwd())
    )
    return next(c for c in fake_gh.calls() if c.startswith("pr comment"))


def test_the_notice_names_an_untrusted_author_as_the_cause(fake_gh):
    cfg = GhConfig(root=Path.cwd(), owner="theowner", trusted_authors=("theowner",))
    notice = _notice(fake_gh, Verdict.judge(_green("outsider"), cfg))
    assert "@theowner" in notice and "@outsider" in notice
    assert "author outsider is not in [merge_train] trusted_authors" in notice
    assert "awaiting your review" in notice  # the once-only marker survives


def test_the_notice_names_the_label_not_the_author_when_the_author_is_trusted(fake_gh):
    """Copilot on #1079: a trusted author holding `vibey-gh:external-repair` was told the
    author was not on the trusted list -- a false explanation for a true hold."""
    cfg = GhConfig(root=Path.cwd(), owner="theowner", trusted_authors=("theowner", "bot"))
    verdict = Verdict.judge(_green("bot", labels=[PrAutomation.EXTERNAL_REPAIR_LABEL]), cfg)
    notice = _notice(fake_gh, verdict)
    assert f"it carries the {PrAutomation.EXTERNAL_REPAIR_LABEL} label" in notice
    assert "not in [merge_train] trusted_authors" not in notice
    assert "trusted list" not in notice
    assert "awaiting your review" in notice


def test_the_hold_notice_asks_for_a_human_merge_not_an_approval(fake_gh):
    """An approval no longer releases a stranger's pull request to the train, so telling
    the owner "approve it and the next train will take it" would be a false promise."""
    cfg = GhConfig(root=Path.cwd(), owner="theowner")
    fake_gh.script(
        {
            "pr edit 7 --add-label needs-human-review": {},
            "pr view 7 --json comments -q .comments[].body": {"out": ""},
        },
    )
    Verdict.hold_for_review(a_held_verdict(), cfg, forge=GitHubForge(root=Path.cwd()))
    comment = next(c for c in fake_gh.calls() if c.startswith("pr comment"))
    assert "merge it yourself" in comment
    assert "next train will take it" not in comment


def test_merge_train_trust_without_an_owner():
    cfg = GhConfig(root=Path.cwd(), owner="", trusted_authors=("trusted",))
    verdict = Verdict.judge({"number": 7, "title": "t", "author": {"login": "trusted"}}, cfg)
    assert "PR automation gates have not passed" in verdict.reason


def test_event_driven_merge_guards_and_single_pr_lookup():
    cfg = GhConfig(root=Path.cwd(), owner="owner", trusted_authors=("owner",))
    trusted_without_gate = Verdict.judge(
        {"number": 1, "title": "t", "author": {"login": "owner"}}, cfg
    )
    assert "PR automation gates have not passed" in trusted_without_gate.reason
    unreviewed = Verdict.judge({"number": 1, "title": "t", "author": {"login": "outsider"}}, cfg)
    # Held before its gates have even reported: whether they pass changes nothing.
    assert unreviewed.held_for_review
    assert unreviewed.reason.startswith("needs a human merge: author outsider")
    behind = Verdict.judge(
        {"number": 1, "title": "t", "author": {"login": "owner"}, "mergeStateStatus": "BEHIND"},
        cfg,
    )
    assert "behind" in behind.reason
    blocked = Verdict.judge(
        {
            "number": 1,
            "title": "t",
            "author": {"login": "owner"},
            "labels": [PrAutomation.BLOCKED_LABEL],
        },
        cfg,
    )
    assert "operator" in blocked.reason
    outsider = Verdict.judge(_green("outsider"), cfg)
    # Both gates green is a model's verdict, not a person's (ADR-0053 rejects "trust the
    # model to notice"), so a stranger's pull request is held for a human merge.
    assert not outsider.ready
    assert outsider.held_for_review
    assert Verdict.judge(_green("owner"), cfg).ready
    forge = RecordingForge(change_request_facts=({"number": 9}, ""))
    assert Verdict.pull_request(9, forge=forge) == {"number": 9, "statusCheckRollup": []}
    assert Verdict.open_pull_requests(cfg, 9, forge=forge) == [
        {"number": 9, "statusCheckRollup": []}
    ]
    assert Verdict.method_for({"baseRefName": "main"}, cfg, "squash") == "rebase"
    assert Verdict.method_for({"baseRefName": "develop"}, cfg, "merge") == "merge"

    draft = Verdict.judge(
        {"number": 8, "title": "t", "isDraft": True, "author": {"login": "outsider"}}, cfg
    )
    assert draft.held_for_review is False  # a draft is the contributor's to fix


def test_read_text_uses_the_value_when_the_path_probe_itself_fails():
    """`_read_text` accepts a literal value, a path, or `-`. Deciding which means probing
    the filesystem, and that probe can itself raise: a long inline JSON payload can exceed
    the platform's filename limit. The value must still be usable when it does — the probe
    failing says nothing about the value being valid.
    """
    from vibey.cli.gh.services.cli import Cli

    # One path component longer than any filesystem allows, so the probe itself raises.
    payload = '{"pass": true, "note": "' + "a" * 5000 + '"}'
    assert Cli._read_text(payload) == payload


def test_owed_at_rederives_against_an_arbitrary_committed_head(repo):
    """#254: the merge-time question. A head that gained code changes after the last
    bump owes a release commit; a head with a staged bump owes nothing; docs-only
    heads owe nothing."""
    import subprocess

    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
    from vibey.infrastructure.gh.services.versioning import Versioning

    def git(*a):
        subprocess.run(["git", *a], cwd=repo, capture_output=True, check=True)

    (repo / ".vibey-gh.toml").write_text(
        '[version]\nfiles = ["src/__init__.py", "manifest.json"]\n'
        'code_paths = ["src/"]\ncontent_paths = ["content/"]\n',
        encoding="utf-8",
    )
    (repo / "src").mkdir()
    (repo / "src" / "__init__.py").write_text('__version__ = "1.0.0"\n')
    (repo / "manifest.json").write_text('{"metadata": {"version": "1.0.0"}}\n')
    git("add", "-A")
    git("commit", "-qm", "base")
    cfg = InfrastructureGhConfig.load_config(repo)
    git("branch", "release-line")
    (repo / "src" / "mod.py").write_text("x = 1\n")
    git("add", "-A")
    git("commit", "-qm", "feat: code change without a bump")
    owed, why = Versioning.owed_at(cfg, "release-line", "HEAD")
    assert owed is not None and "code changed" in why

    (repo / "src" / "__init__.py").write_text('__version__ = "1.1.0"\n')
    (repo / "manifest.json").write_text('{"metadata": {"version": "1.1.0"}}\n')
    git("add", "-A")
    git("commit", "-qm", "chore(release): 1.1.0")
    owed, why = Versioning.owed_at(cfg, "release-line", "HEAD")
    assert owed is None and "deliberate bump" in why

    owed, why = Versioning.owed_at(cfg, "no-such-ref", "HEAD")
    assert owed is None and "refusing to guess" in why
    owed, why = Versioning.owed_at(cfg, "release-line", "also-no-such-ref")
    assert owed is None and "refusing to guess" in why


def test_the_train_holds_an_unbumped_promotion(repo):
    """#254's teeth: a promotion whose current head owes a bump is not ready, and the
    reason names the exact release commit owed."""
    from dataclasses import replace

    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
    from vibey.infrastructure.gh.services.verdict import Verdict
    from vibey.infrastructure.gh.services.versioning import Versioning

    # The promotion is the owner's own pull request: a stranger's would be held first.
    cfg = replace(InfrastructureGhConfig.load_config(repo), owner="owner")
    promotion = {
        "number": 9,
        "title": "chore(release): 1.0.0",
        "author": {"login": "owner"},
        "isDraft": False,
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "CLEAN",
        "reviewDecision": "",
        "labels": [],
        "statusCheckRollup": [
            {
                "name": "PR evaluate / gate",
                "status": "COMPLETED",
                "conclusion": "SUCCESS",
            },
            {
                "name": "PR review / gate",
                "status": "COMPLETED",
                "conclusion": "SUCCESS",
            },
        ],
        "baseRefName": cfg.release_branch,
        "headRefName": cfg.integration_branch,
        "headRefOid": "deadbeef",
    }

    def versions(owed, why, version=None):
        return StandIn.over(
            Versioning,
            owed_at=lambda c, since, head: (owed, why),
            read_version_at=lambda c, ref: version,
        )

    verdict = Verdict.judge(
        promotion, cfg, versioning=versions("1.1.0", "only internal code changed")
    )
    assert not verdict.ready
    assert "chore(release): 1.1.0" in (verdict.reason or "")

    verdict = Verdict.judge(
        promotion, cfg, versioning=versions(None, "a deliberate bump is in place")
    )
    assert verdict.ready

    # Under `[version] max_major`, a head carrying a version above the cap is held: merging
    # it would publish a major the project has not declared. At or under it, ready.
    capped = replace(cfg, max_major=0)
    refusal = "4.6.0 is above [version] max_major = 0; refusing to derive"
    verdict = Verdict.judge(promotion, capped, versioning=versions(None, refusal, "4.6.0"))
    assert not verdict.ready
    assert verdict.reason == f"promotion would publish a version above the cap — {refusal}"
    assert Verdict.judge(promotion, capped, versioning=versions(None, refusal, "0.3.0")).ready


# ------------------------------------------------------- the fallback distribution as a key


@pytest.mark.parametrize(
    "value",
    ["", "   ", "vibey extras", "vibey[azure]", "vibey;rm -rf /", "../vibey", "vibey/gh", "-vibey"],
)
def test_fallback_package_refuses_anything_that_is_not_a_distribution_name(value, tmp_path):
    """This string is rendered into a shell command in a generated workflow and a hook.

    A PEP 508 name cannot carry a space, a quote, a semicolon or a slash, so requiring
    one keeps the rendered line a single argument by construction rather than by
    escaping it afterwards.
    """
    (tmp_path / ".git").mkdir()
    (tmp_path / ".vibey-gh.toml").write_text(
        f'[install]\nfallback_package = "{value}"\n', encoding="utf-8"
    )
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    with pytest.raises(ValueError, match="install.fallback_package"):
        InfrastructureGhConfig.load_config(tmp_path)


def test_fallback_package_defaults_to_vibey_and_is_read_from_config(tmp_path):
    from vibey.infrastructure.gh.services.action import Action
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    assert GhConfig(root=tmp_path).fallback_package == Action.FALLBACK_DISTRIBUTION

    (tmp_path / ".git").mkdir()
    (tmp_path / ".vibey-gh.toml").write_text(
        '[install]\nfallback_package = "acme-conductor"\n', encoding="utf-8"
    )
    assert InfrastructureGhConfig.load_config(tmp_path).fallback_package == "acme-conductor"


def test_the_workflow_fallback_and_the_hook_advice_name_the_same_package(repo):
    """One key, because two literals in two files is how they came to disagree.

    The pre-push hook went on telling people to `pip install vibey-gh` for as long as
    nobody happened to read it, while every rendered workflow had moved to `vibey`.
    """
    from vibey.infrastructure.gh.services.action import Action

    cfg = GhConfig(root=repo, fallback_package="acme-conductor")
    workflow = Action.render_workflow(Action.WORKFLOWS / "merge-train.yml", cfg)
    hook = Action.render_hook(Action.TEMPLATES / "pre-push", cfg)

    assert "python -m pip install --quiet acme-conductor\n" in workflow
    assert "pip install acme-conductor" in hook
    assert "vibey-gh\n" not in hook
    # No placeholder survives into either rendered artefact.
    assert "__VIBEY_GH_FALLBACK_PACKAGE__" not in workflow
    assert "__VIBEY_GH_FALLBACK_PACKAGE__" not in hook


def test_a_renamed_fallback_is_still_pinnable(repo):
    """`pin_version` decorates whatever name the key gives, not a hard-coded one."""
    from vibey.infrastructure.gh.services.action import Action

    (repo / "pyproject.toml").write_text(
        '[project]\nname = "acme-conductor"\nversion = "7.1.0"\n', encoding="utf-8"
    )
    text = Action.render_workflow(
        Action.WORKFLOWS / "merge-train.yml",
        GhConfig(root=repo, fallback_package="acme-conductor", pin_version=True),
    )
    assert 'python -m pip install --quiet "acme-conductor==7.1.0"\n' in text


def test_installed_compares_hooks_against_the_rendered_template_not_the_raw_one(repo):
    """A rendered hook must still be exactly reproducible — that is what drift needs."""
    from vibey.infrastructure.gh.services.action import Action

    cfg = GhConfig(root=repo, fallback_package="acme-conductor")
    Action.install(cfg, hooks_path=False)
    assert "pip install acme-conductor" in (repo / ".githooks" / "pre-push").read_text()
    assert Action.installed(cfg, local=False)[0] is True
    # The RAW template would not match, so a comparison against it would report drift
    # on a correctly installed hook.
    assert Action.installed(GhConfig(root=repo), local=False)[0] is False


# --------------------------------------------- the version and the pin move together


def test_a_bump_rerenders_every_workflow_whose_pin_the_version_decides(repo):
    """Otherwise the bump leaves every deployed workflow pinning the PREVIOUS release.

    The drift check CI runs against the deployed copies then fails on the release commit
    itself, blocking the promotion that produced it — exactly the lockfile's failure mode.
    """
    from vibey.infrastructure.gh.services.action import Action
    from vibey.infrastructure.gh.services.versioning import Versioning

    (repo / "pyproject.toml").write_text(
        '[project]\nname = "vibey-engine"\nversion = "1.0.0"\n', encoding="utf-8"
    )
    cfg = GhConfig(root=repo, pin_version=True, version_files=("pyproject.toml",))
    Action.install(cfg, hooks_path=False)
    assert 'python -m pip install --quiet "vibey-engine==1.0.0"' in (
        repo / ".github" / "workflows" / "merge-train.yml"
    ).read_text(encoding="utf-8")

    written = Versioning.apply_version(cfg, "1.1.0")

    assert ".github/workflows/merge-train.yml" in written
    assert 'python -m pip install --quiet "vibey-engine==1.1.0"' in (
        repo / ".github" / "workflows" / "merge-train.yml"
    ).read_text(encoding="utf-8")
    assert Action.installed(cfg, local=False)[0] is True


def test_a_bump_rerenders_nothing_where_the_version_pins_nothing(repo):
    """An adopter that never turned the pin on renders nothing from the version."""
    from vibey.infrastructure.gh.services.action import Action
    from vibey.infrastructure.gh.services.versioning import Versioning

    (repo / "pyproject.toml").write_text(
        '[project]\nname = "vibey-engine"\nversion = "1.0.0"\n', encoding="utf-8"
    )
    cfg = GhConfig(root=repo, version_files=("pyproject.toml",))
    Action.install(cfg, hooks_path=False)
    written = Versioning.apply_version(cfg, "1.1.0")
    assert written == ["pyproject.toml"]


def test_a_bump_rerenders_nothing_when_the_workflows_were_never_deployed(repo):
    """`rerender_version_pinned` skips a managed workflow this repository does not have."""
    from vibey.infrastructure.gh.services.action import Action

    (repo / "pyproject.toml").write_text(
        '[project]\nname = "vibey-engine"\nversion = "1.0.0"\n', encoding="utf-8"
    )
    assert Action.rerender_version_pinned(GhConfig(root=repo, pin_version=True)) == []


# ------------------------------------------------------------------ CITATION.cff


CITATION = """\
cff-version: 1.2.0
title: thing
version: 0.6.0
date-released: "2026-09-14"
preferred-citation:
  type: article
  version: 9.9.9
"""


def test_a_citation_file_is_bumped_without_touching_the_format_version(repo):
    """`cff-version:` is the FORMAT version and must never move with the release.

    It sits two lines above the software's own `version:` in every CITATION.cff, and a
    naive `version:` match would take it. The nested `version:` under
    `preferred-citation:` is indented, so the column-zero anchor excludes it too.
    """
    from vibey.infrastructure.gh.services.versioning import Versioning

    (repo / "CITATION.cff").write_text(CITATION, encoding="utf-8")
    cfg = GhConfig(root=repo, version_files=("CITATION.cff",))

    assert Versioning.read_version(cfg) == "0.6.0"
    assert Versioning.apply_version(cfg, "1.0.0") == ["CITATION.cff"]

    text = (repo / "CITATION.cff").read_text(encoding="utf-8")
    assert "cff-version: 1.2.0\n" in text
    assert "\nversion: 1.0.0\n" in text
    assert "  version: 9.9.9\n" in text


def test_a_citation_file_gets_its_release_date_beside_its_version(repo):
    """`date-released:` moves with `version:`, keeping its quoting; the nested ones do not.

    It sat three releases stale in vibey's own CITATION.cff because nothing wrote it, and
    GitHub prints it in "Cite this repository" beside the version that did move.
    """
    from datetime import UTC, date, datetime

    from vibey.infrastructure.gh.services.versioning import Versioning

    (repo / "CITATION.cff").write_text(
        CITATION + "references:\n  - date-released: 2001-01-01\n", encoding="utf-8"
    )
    cfg = GhConfig(root=repo, version_files=("CITATION.cff",))

    Versioning.apply_version(cfg, "1.0.0", released=date(2026, 9, 30))
    text = (repo / "CITATION.cff").read_text(encoding="utf-8")
    assert '\ndate-released: "2026-09-30"\n' in text
    assert "  - date-released: 2001-01-01\n" in text

    Versioning.apply_version(cfg, "1.0.1")
    today = datetime.now(UTC).date().isoformat()
    assert f'\ndate-released: "{today}"\n' in (repo / "CITATION.cff").read_text(encoding="utf-8")


def test_a_citation_file_without_a_release_date_gains_none(repo):
    from vibey.infrastructure.gh.services.versioning import Versioning

    (repo / "CITATION.cff").write_text("cff-version: 1.2.0\nversion: 0.1.0\n", encoding="utf-8")
    cfg = GhConfig(root=repo, version_files=("CITATION.cff",))
    Versioning.apply_version(cfg, "0.2.0")
    assert (repo / "CITATION.cff").read_text(
        encoding="utf-8"
    ) == "cff-version: 1.2.0\nversion: 0.2.0\n"


def test_a_citation_file_is_read_at_a_ref(repo):
    import subprocess

    from vibey.infrastructure.gh.services.versioning import Versioning

    (repo / "CITATION.cff").write_text(CITATION, encoding="utf-8")
    subprocess.run(["git", "add", "CITATION.cff"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "chore: citation", "--no-verify"], cwd=repo, check=True)
    cfg = GhConfig(root=repo, version_files=("CITATION.cff",))
    assert Versioning.read_version_at(cfg, "HEAD") == "0.6.0"


def test_a_citation_file_without_a_version_is_an_error_not_a_silent_skip(repo):
    from vibey.infrastructure.gh.services.versioning import Versioning

    (repo / "CITATION.cff").write_text("cff-version: 1.2.0\ntitle: thing\n", encoding="utf-8")
    cfg = GhConfig(root=repo, version_files=("CITATION.cff",))
    with pytest.raises(RuntimeError, match="expected one top-level version:"):
        Versioning.apply_version(cfg, "1.0.0")


def test_a_citation_file_with_no_version_falls_through_to_the_next_file(repo):
    """A reader that stopped at the first LISTED file would answer None here.

    The contract is "the first file that actually yields a version", so a citation file
    a project has not filled in yet must not mask the one that has.
    """
    import subprocess

    from vibey.infrastructure.gh.services.versioning import Versioning

    (repo / "CITATION.cff").write_text("cff-version: 1.2.0\ntitle: thing\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text(
        '[project]\nname = "thing"\nversion = "2.5.0"\n', encoding="utf-8"
    )
    cfg = GhConfig(root=repo, version_files=("CITATION.cff", "pyproject.toml"))

    assert Versioning.read_version(cfg) == "2.5.0"

    subprocess.run(["git", "add", "CITATION.cff", "pyproject.toml"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "chore: both", "--no-verify"], cwd=repo, check=True)
    assert Versioning.read_version_at(cfg, "HEAD") == "2.5.0"


@pytest.mark.parametrize(
    ("staged", "message", "owed"),
    [
        # a staged minor, then a break: the range owes the major (#393)
        ("1.1.0", "feat!: drop the old flag", "2.0.0"),
        # a staged major already covers the break: kept
        ("2.0.0", "feat!: drop the old flag", None),
        # a staged minor over a minor-only range: kept, never doubled
        ("1.1.0", "feat: a new page", None),
        # a staged version this module cannot read is left exactly as it was
        ("1.1.0rc1", "feat!: drop the old flag", None),
    ],
)
def test_a_staged_bump_is_raised_only_when_the_range_owes_more(repo, staged, message, owed):
    import subprocess

    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
    from vibey.infrastructure.gh.services.versioning import Versioning

    def git(*a):
        subprocess.run(["git", *a], cwd=repo, capture_output=True, check=True)

    def stamp(version):
        (repo / "src" / "__init__.py").write_text(f'__version__ = "{version}"\n')
        (repo / "manifest.json").write_text(f'{{"metadata": {{"version": "{version}"}}}}\n')

    (repo / ".vibey-gh.toml").write_text(
        '[version]\nfiles = ["src/__init__.py", "manifest.json"]\n'
        'code_paths = ["src/"]\ncontent_paths = ["content/"]\n',
        encoding="utf-8",
    )
    (repo / "src").mkdir()
    stamp("1.0.0")
    git("add", "-A")
    git("commit", "-qm", "base")
    cfg = InfrastructureGhConfig.load_config(repo)
    git("branch", "release-line")
    stamp(staged)
    git("add", "-A")
    git("commit", "-qm", f"chore(release): {staged}")
    (repo / "content").mkdir()
    (repo / "content" / "page.md").write_text("new\n")
    git("add", "-A")
    git("commit", "-qm", message)

    decided, why = Versioning.decide(cfg, "release-line")
    assert decided == owed
    if owed is None:
        assert "deliberate bump" in why
    else:
        assert why.startswith(f"staged {staged} raised to {owed}:")
        assert "declares a break" in why
    # the merge-time re-derivation (#254) asks the same question and gets the same answer
    assert Versioning.owed_at(cfg, "release-line", "HEAD")[0] == owed


def test_a_staged_bump_over_a_range_that_reaches_no_user_is_kept(repo):
    """#393's rule never manufactures a release: a range that owes nothing keeps the
    staged bump exactly as the deliberate bump it is."""
    import subprocess

    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
    from vibey.infrastructure.gh.services.versioning import Versioning

    def git(*a):
        subprocess.run(["git", *a], cwd=repo, capture_output=True, check=True)

    # The version files sit outside code_paths and content_paths, so the bump commit
    # and the docs change after it reach no installed user.
    (repo / ".vibey-gh.toml").write_text(
        '[version]\nfiles = ["manifest.json"]\ncode_paths = ["src/"]\ncontent_paths = ["content/"]\n',
        encoding="utf-8",
    )
    (repo / "manifest.json").write_text('{"metadata": {"version": "1.0.0"}}\n')
    git("add", "-A")
    git("commit", "-qm", "base")
    cfg = InfrastructureGhConfig.load_config(repo)
    git("branch", "release-line")
    (repo / "manifest.json").write_text('{"metadata": {"version": "1.1.0"}}\n')
    (repo / "docs.md").write_text("words\n")
    git("add", "-A")
    git("commit", "-qm", "feat!: a break in the docs only")
    decided, why = Versioning.decide(cfg, "release-line")
    assert decided is None and "deliberate bump" in why


def _regen_repo(tmp_path: Path) -> Path:
    """A git work tree with a version file and a page that embeds the version."""
    (tmp_path / "v.py").write_text('__version__ = "1.2.3"\n')
    (tmp_path / "page.md").write_text("at 1.2.3\n")
    (tmp_path / "render.py").write_text(
        "import pathlib, re\n"
        "v = re.search(r'\"(.+)\"', pathlib.Path('v.py').read_text()).group(1)\n"
        "pathlib.Path('page.md').write_text(f'at {v}\\n')\n"
    )
    for argv in (["init", "-q"], ["add", "-A"]):
        subprocess.run(["git", *argv], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init"],
        cwd=tmp_path,
        check=True,
    )
    return tmp_path


def _regen_cfg(root: Path, *commands: tuple[str, ...]) -> GhConfig:
    return GhConfig(root=root, version_files=("v.py",), version_regenerate=commands)


def test_a_declared_regenerator_rewrites_what_embeds_the_version_into_the_bump(tmp_path):
    """4.1.0's release commit left the continuation prompts reading 4.0.0 (2026-10-05)."""
    root = _regen_repo(tmp_path)
    (root / "notes.txt").write_text("an unrelated edit\n")

    written = Versioning.apply_version(_regen_cfg(root, ("python", "render.py")), "1.3.0")

    assert written == ["v.py", "page.md"]
    assert (root / "page.md").read_text() == "at 1.3.0\n"


def test_a_dev_build_does_not_regenerate(tmp_path):
    root = _regen_repo(tmp_path)

    written = Versioning.apply_version(
        _regen_cfg(root, ("python", "render.py")), "1.3.0.dev4", regenerate=False
    )

    assert written == ["v.py"]
    assert (root / "page.md").read_text() == "at 1.2.3\n"


def test_a_regenerator_that_fails_stops_the_release(tmp_path):
    root = _regen_repo(tmp_path)
    with pytest.raises(RuntimeError, match=r"version\.regenerate .*failed: cannot render"):
        Versioning.apply_version(
            _regen_cfg(root, ("python", "-c", "raise SystemExit('cannot render')")), "1.3.0"
        )


def test_regenerating_outside_a_work_tree_is_refused(tmp_path):
    (tmp_path / "v.py").write_text('__version__ = "1.2.3"\n')
    with pytest.raises(RuntimeError, match="needs a git work tree"):
        Versioning.apply_version(_regen_cfg(tmp_path, ("python", "-c", "pass")), "1.3.0")


def test_no_regenerators_touch_nothing_and_need_no_git(tmp_path):
    (tmp_path / "v.py").write_text('__version__ = "1.2.3"\n')
    assert Versioning.apply_version(_regen_cfg(tmp_path), "1.3.0") == ["v.py"]


@pytest.mark.parametrize(
    "raw", ["python render.py", [[]], [["python", ""]], [["python", 3]], ["python"]]
)
def test_regenerate_must_be_a_list_of_argv_lists(tmp_path, raw):
    (tmp_path / ".vibey-gh.toml").write_text(f"[version]\nregenerate = {json.dumps(raw)}\n")
    with pytest.raises(ValueError, match="version.regenerate"):
        InfrastructureGhConfig.load_config(tmp_path)


@pytest.mark.parametrize("raw", ['"4.6.0"', '"1"', '"10.20.30.40"'])
def test_install_pin_is_read_as_a_release(tmp_path, raw):
    (tmp_path / ".vibey-gh.toml").write_text(f"[install]\npin_version = true\npin = {raw}\n")
    assert InfrastructureGhConfig.load_config(tmp_path).pin == raw.strip('"')


def test_install_pin_is_unset_by_default(tmp_path):
    assert InfrastructureGhConfig.load_config(tmp_path).pin is None


@pytest.mark.parametrize(
    "raw",
    [
        '""',
        '"latest"',
        '"4.6.0rc1"',
        '"==4.6.0"',
        '">=4"',
        '"4.6.0; rm -rf /"',
        '" 4.6.0"',
        '"4..6"',
        "4.6",
        "true",
    ],
)
def test_install_pin_must_be_an_exact_release(tmp_path, raw):
    """Rendered into `pip install "<package>==<pin>"`: a release segment and nothing else."""
    (tmp_path / ".vibey-gh.toml").write_text(f"[install]\npin_version = true\npin = {raw}\n")
    with pytest.raises(ValueError, match=r"install\.pin must be"):
        InfrastructureGhConfig.load_config(tmp_path)


def test_install_pin_without_pin_version_is_refused(tmp_path):
    """A key that silently does nothing is the defect fallback_pin exists to end."""
    (tmp_path / ".vibey-gh.toml").write_text('[install]\npin = "4.6.0"\n')
    with pytest.raises(ValueError, match=r"install\.pin needs install\.pin_version = true"):
        InfrastructureGhConfig.load_config(tmp_path)


@pytest.mark.parametrize("raw", ['"0"', "true", "false", "-1", "1.5", "[0]"])
def test_max_major_must_be_a_non_negative_int(tmp_path, raw):
    (tmp_path / ".vibey-gh.toml").write_text(f"[version]\nmax_major = {raw}\n")
    with pytest.raises(ValueError, match=r"version\.max_major"):
        InfrastructureGhConfig.load_config(tmp_path)


@pytest.mark.parametrize(("raw", "expected"), [("0", 0), ("1", 1), (None, None)])
def test_max_major_is_read_as_an_int_or_left_unset(tmp_path, raw, expected):
    line = "" if raw is None else f"max_major = {raw}\n"
    (tmp_path / ".vibey-gh.toml").write_text(f"[version]\n{line}")
    assert InfrastructureGhConfig.load_config(tmp_path).max_major == expected


def test_regenerate_is_read_as_argv_tuples(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[version]\nregenerate = [["python", "scripts/render.py", "render"]]\n'
    )
    assert InfrastructureGhConfig.load_config(tmp_path).version_regenerate == (
        ("python", "scripts/render.py", "render"),
    )


def test_promotion_schedules_default_to_the_weekly_backstop(tmp_path):
    assert InfrastructureGhConfig.load_config(tmp_path).promotion_schedules == ("17 8 * * 1",)


def test_promotion_schedules_are_read_and_deduplicated(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[promotion]\nschedules = ["17 8 * * 1", "17 8 1 * *", "17 8 1 * *"]\n'
    )
    assert InfrastructureGhConfig.load_config(tmp_path).promotion_schedules == (
        "17 8 * * 1",
        "17 8 1 * *",
    )


@pytest.mark.parametrize(
    "raw", ['"17 8 * * 1"', '["17 8 * *"]', '["17 8 * * 1\\" ]"]', '["@monthly"]', "[3]"]
)
def test_a_promotion_schedule_must_be_a_five_field_cron(tmp_path, raw):
    (tmp_path / ".vibey-gh.toml").write_text(f"[promotion]\nschedules = {raw}\n")
    if raw == '"17 8 * * 1"':  # a bare string is one cron, read as a list of one
        assert InfrastructureGhConfig.load_config(tmp_path).promotion_schedules == ("17 8 * * 1",)
        return
    with pytest.raises(ValueError, match="promotion.schedules"):
        InfrastructureGhConfig.load_config(tmp_path)


def test_the_promotion_template_carries_the_declared_schedules():
    text = (
        "on:\n  workflow_run:\n    types: [completed]\n"
        + Action.PROMOTION_SCHEDULE
        + "  workflow_dispatch:\n"
    )
    assert Action._promotion_schedules(text, ("17 8 * * 1",)) == text
    monthly = Action._promotion_schedules(text, ("17 8 * * 1", "17 8 1 * *"))
    assert '    - cron: "17 8 * * 1"\n    - cron: "17 8 1 * *"\n  workflow_dispatch' in monthly
    assert "schedule:" not in Action._promotion_schedules(text, ())
    assert Action._promotion_schedules("no schedule here", ("1 1 1 1 1",)) == "no schedule here"


def test_the_shipped_promotion_template_spells_the_default_it_rewrites():
    template = (
        Path(inspect.getfile(Action)).parent.parent
        / "templates"
        / "workflows"
        / "promote-to-main.yml"
    )
    assert Action.PROMOTION_SCHEDULE in template.read_text(encoding="utf-8")


def test_self_source_declared_tells_a_written_value_from_the_default(tmp_path):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    assert InfrastructureGhConfig.load_config(tmp_path).self_source_declared is False
    (tmp_path / ".vibey-gh.toml").write_text('[install]\nself_source = "."\n')
    assert InfrastructureGhConfig.load_config(tmp_path).self_source_declared is True
