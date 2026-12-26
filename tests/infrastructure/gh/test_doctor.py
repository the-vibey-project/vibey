# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The doctor: will the automation actually work?

Each test encodes one adoption failure that cost real debugging on a live repository.
"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

import pytest

import vibey.infrastructure.gh.services.finding as doctor
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.finding import Finding
from vibey.infrastructure.gh.services.git_origin_reader import GitOriginReader
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.platform_config import PlatformConfig


@pytest.fixture(autouse=True)
def _outside_github_actions(monkeypatch):
    """CI is itself a GitHub runner, which is one of the things the doctor reports on."""
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)


@pytest.fixture(autouse=True)
def _outside_github_actions(monkeypatch):
    """CI is itself a GitHub runner, which is one of the things the doctor reports on."""
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)


def _repo(tmp_path: Path, toml: str = "") -> Path:
    (tmp_path / ".vibey-gh.toml").write_text(toml)
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    return tmp_path


def test_a_key_in_the_wrong_section_is_named(tmp_path):
    """The near-miss this encodes: a GA id inserted under a comment that merely mentioned
    [documentation] — silently ignored, GA_ID rendered empty, every check green."""
    _repo(tmp_path, '[install]\ngoogle_analytics_id = "G-XXXX"\npin_version = true\n')
    findings = Finding.diagnose(root=tmp_path)
    assert any("google_analytics_id" in f.message and f.severity == "error" for f in findings)


def test_every_key_the_loader_reads_is_a_key_doctor_knows(tmp_path):
    """`install.self_source` was read by the loader, used by this repository, and reported as
    ignored — an ERROR telling an adopter to delete a setting that works."""
    _repo(tmp_path, '[install]\nself_source = "src/vibey/infrastructure/gh"\n')
    findings = Finding.diagnose(root=tmp_path)
    # Bound to a name first: black and `ruff format` disagree about how to wrap a long
    # assert whose message trails a comprehension, and this file is gated by both.
    ignored = [f for f in findings if "self_source" in f.message]
    assert not ignored, "self_source is read by the loader; doctor must not call it unknown"


def test_every_section_the_loader_reads_is_a_section_doctor_knows():
    """The guard that makes the previous test unnecessary to write again.

    `_SECTION_KEYS` is hand-written for the sections whose keys load onto `GhConfig` itself,
    so it drifts from the loader silently — and the drift is not a missing hint, it is an
    ERROR that exits nonzero and tells an adopter their valid table "does nothing". Three
    sections had already fallen out this way (`social_signals`, `tidy`, `workflow_names`)
    while `[tidy]` had a documented section of its own and is named in this repository's own
    configuration comments.

    Asserted against the loader itself rather than a second hand-written list, because a
    hand-written list is the thing that broke.
    """
    source = (Path(doctor.__file__).parent / "infrastructure_gh_config.py").read_text()
    # `(?<![A-Za-z_])` so `rulesets_data.get(...)` — a nested table — is not mistaken for a
    # top-level section.
    loader_sections = set(re.findall(r'(?<![A-Za-z_])data\.get\("([a-z_]+)"', source))
    assert loader_sections, "the extraction found nothing; the loader's shape must have changed"
    unknown = sorted(loader_sections - set(Finding._SECTION_KEYS))
    assert not unknown, f"doctor would call these valid sections unknown: {unknown}"


def test_every_key_the_loader_reads_from_a_hand_written_section_is_a_key_doctor_knows():
    """The section-level guard above stopped at sections, so the same drift recurred one key
    at a time: `install.self_source`, then `version.regenerate`, an ERROR telling this
    repository its own release step "does nothing" while the loader ran it.

    The keys come from the loader's source, section by section, through the local names it
    binds each table to (`ver = data.get("version", {})` ... `ver.get("regenerate")`)."""
    source = (Path(doctor.__file__).parent / "infrastructure_gh_config.py").read_text()
    sections = {
        alias: section
        for alias, section in re.findall(
            r'^\s+(\w+) = data\.get\("([a-z_]+)", \{\}\)', source, re.MULTILINE
        )
    }
    assert sections.get("ver") == "version", "the loader's aliasing changed; adapt this test"
    unknown: list[str] = []
    for alias, section in sections.items():
        allowed = Finding._SECTION_KEYS.get(section)
        if allowed is None:
            continue
        read = set(re.findall(rf'(?<![A-Za-z_]){alias}\.get\("([a-z_]+)"', source))
        read |= set(re.findall(rf'(?<![A-Za-z_]){alias}\["([a-z_]+)"\]', source))
        read |= set(re.findall(rf'"([a-z_]+)" in {alias}\b', source))
        unknown += [f"[{section}] {key}" for key in sorted(read - allowed)]
    assert not unknown, f"doctor would call these keys the loader reads unknown: {unknown}"


def test_every_configuration_this_repository_ships_passes_its_own_doctor():
    """`vibey-gh doctor` reported an error on develop's own `.vibey-gh.toml` for a key the
    loader reads (#1665): the tool that checks every adopter's configuration was wrong about
    its author's, and a doctor that cries wolf at its author stops being believed."""
    repo = Path(__file__).resolve().parents[3]
    configs = sorted(repo.rglob(".vibey-gh.toml"))
    configs = [c for c in configs if not {".venv", "node_modules"} & set(c.parts)]
    assert configs, "no .vibey-gh.toml found; the repository layout changed"
    for config in configs:
        errors = [f.message for f in Finding.diagnose(root=config.parent) if f.severity == "error"]
        assert not errors, f"{config.relative_to(repo)}: {errors}"


def test_an_unknown_section_is_named(tmp_path):
    _repo(tmp_path, "[documentaton]\nenabled = true\n")
    findings = Finding.diagnose(root=tmp_path)
    assert any("[documentaton] is not a section" in f.message for f in findings)


def test_nested_fallback_keys_are_checked(tmp_path):
    _repo(tmp_path, '[pr_automation.fallback]\nrunner = "x"\n')
    findings = Finding.diagnose(root=tmp_path)
    assert any("pr_automation.fallback] runner is not a key" in f.message for f in findings)


def test_enabled_gate_without_the_workflow_is_the_stuck_train(tmp_path):
    """pr_automation.enabled defaults true; without pr-evaluate.yml/pr-review.yml the merge
    train refuses every pull request — green, mergeable, stuck forever."""
    _repo(tmp_path)
    findings = Finding.diagnose(root=tmp_path)
    assert any("merge train will refuse every pull request" in f.message for f in findings)
    (tmp_path / ".github" / "workflows" / "pr-evaluate.yml").write_text("name: PR evaluate\n")
    (tmp_path / ".github" / "workflows" / "pr-review.yml").write_text("name: PR review\n")
    assert not any("merge train" in f.message for f in Finding.diagnose(root=tmp_path))


def test_the_starter_config_declines_the_gate_and_gets_a_note_not_an_error(
    tmp_path, capsys, monkeypatch
):
    """The README's starter config took neither the gate nor the merge train, and every
    adopter using it got an ERROR and exit 1 for a train that did not exist (#264)."""
    _repo(tmp_path, '[install]\nworkflows = ["provenance.yml"]\n')
    findings = Finding.diagnose(root=tmp_path)
    assert [f.severity for f in findings] == ["info"]
    assert "takes neither pr-evaluate.yml/pr-review.yml nor merge-train.yml" in findings[0].message
    monkeypatch.chdir(tmp_path)
    assert Cli.main(["doctor"]) == 0
    out = capsys.readouterr().out
    assert "  info: pr_automation.enabled is true (the default)" in out
    # A note is not a warning, so the summary must not count it as one.
    assert "the automation should function" in out
    assert "warning(s)" not in out


@pytest.mark.parametrize(
    "workflows",
    [
        '["provenance.yml", "merge-train.yml"]',  # the train is installed, the gates are not
        '["provenance.yml", "pr-evaluate.yml", "pr-review.yml"]',  # the gates are managed, but not on disk
    ],
)
def test_the_stuck_train_stays_an_error_wherever_it_can_happen(tmp_path, workflows):
    _repo(tmp_path, f"[install]\nworkflows = {workflows}\n")
    findings = [f for f in Finding.diagnose(root=tmp_path) if "merge train" in f.message]
    assert [f.severity for f in findings] == ["error"]
    assert "will refuse every pull request" in findings[0].message


def test_ruff_selecting_e_collides_with_the_header(tmp_path):
    _repo(tmp_path, "[pr_automation]\nenabled = false\n")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.ruff]\nline-length = 100\n[tool.ruff.lint]\nselect = ["E", "F"]\n'
    )
    findings = Finding.diagnose(root=tmp_path)
    assert any("fails E501" in f.message for f in findings)
    (tmp_path / "pyproject.toml").write_text(
        '[tool.ruff]\nline-length = 100\n[tool.ruff.lint]\nselect = ["E"]\nignore = ["E501"]\n'
    )
    assert not any("E501" in f.message for f in Finding.diagnose(root=tmp_path))


def test_two_pages_deployers_contend(tmp_path):
    _repo(tmp_path, "[pr_automation]\nenabled = false\n")
    wf = tmp_path / ".github" / "workflows"
    (wf / "docs.yml").write_text("uses: actions/deploy-pages@v4\n")
    (wf / "release-surfaces.yml").write_text("uses: actions/deploy-pages@v4\n")
    findings = Finding.diagnose(root=tmp_path)
    assert any("contend for the same site" in f.message for f in findings)


def test_superseded_headers_are_a_warning(tmp_path):
    _repo(tmp_path, '[pr_automation]\nenabled = false\n[fingerprint]\nsources = ["src/*.py"]\n')
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "old.py").write_text(
        f"# {InfrastructureGhConfig.DEFAULT_SUPERSEDED_TEXTS[1]}\nx = 1\n"
    )
    findings = Finding.diagnose(root=tmp_path)
    assert any(f.severity == "warning" and "superseded" in f.message for f in findings)


def test_a_healthy_repo_is_clean_and_the_cli_says_so(tmp_path, capsys, monkeypatch):
    _repo(tmp_path, "[pr_automation]\nenabled = false\n")
    monkeypatch.chdir(tmp_path)
    assert Cli.main(["doctor"]) == 0
    assert "should function" in capsys.readouterr().out


def test_the_cli_exits_nonzero_on_errors(tmp_path, capsys, monkeypatch):
    _repo(tmp_path)  # enabled-by-default gate, no workflow
    monkeypatch.chdir(tmp_path)
    assert Cli.main(["doctor"]) == 1
    assert "problem(s) that will break the automation" in capsys.readouterr().err


def test_free_form_rulesets_and_dogfood_config_stay_clean(tmp_path):
    """[rulesets] is per-branch free-form; and this repository's own maximal config must
    diagnose clean, or the key maps have drifted from the loader."""
    assert Finding.diagnose(root=Path(__file__).resolve().parents[3]) == []
    _repo(tmp_path, '[rulesets."develop"]\nanything = true\n[pr_automation]\nenabled = false\n')
    assert Finding.diagnose(root=tmp_path) == []


def test_the_cli_reports_warnings_without_failing(tmp_path, capsys, monkeypatch):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    _repo(tmp_path, '[pr_automation]\nenabled = false\n[fingerprint]\nsources = ["src/*.py"]\n')
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "old.py").write_text(
        f"# {InfrastructureGhConfig.DEFAULT_SUPERSEDED_TEXTS[1]}\nx = 1\n"
    )
    monkeypatch.chdir(tmp_path)
    assert Cli.main(["doctor"]) == 0
    assert "no blockers; 1 warning(s)" in capsys.readouterr().out


def test_edge_branches_are_covered(tmp_path):
    """No config file at all; a line-length that fits the header; no workflows dir."""
    # no .vibey-gh.toml -> unknown-key check has nothing to read
    (tmp_path / "pyproject.toml").write_text(
        '[tool.ruff]\nline-length = 400\n[tool.ruff.lint]\nselect = ["E"]\n'
    )
    findings = Finding.diagnose(cfg=GhConfig(root=tmp_path))
    # header fits inside 400 chars -> no E501 finding; no workflows dir -> no contention
    assert findings == [] or all("E501" not in f.message for f in findings)


GITHUB_RUNNER = {"GITHUB_ACTIONS": "true", "GITHUB_SERVER_URL": "https://github.com"}

ACTIONS_WARNING = (
    "GitHub Actions is running this repository's automation, but [platform] kind is 'forgejo' "
    "(the default when undeclared), so every command on the forge adapter talks to forgejo.local. "
    'Declare [platform] kind = "github" in .vibey-gh.toml; or, if GitHub relays a Forgejo source '
    "of truth on purpose, set [platform] host to that Forgejo host."
)


def _platform_findings(root: Path, env: dict[str, str]) -> list[tuple[str, str]]:
    return [
        (f.severity, f.message)
        for f in Finding.diagnose(root=root, env=env)
        if "[platform]" in f.message
    ]


def test_github_actions_with_the_forgejo_default_warns(tmp_path):
    _repo(tmp_path)
    assert _platform_findings(tmp_path, GITHUB_RUNNER) == [("warning", ACTIONS_WARNING)]


def test_forgejo_actions_does_not_warn(tmp_path):
    _repo(tmp_path)
    env = {"GITHUB_ACTIONS": "true", "GITHUB_SERVER_URL": "https://forge.example"}
    assert _platform_findings(tmp_path, env) == []


def test_declared_github_does_not_warn(tmp_path):
    _repo(tmp_path, '[platform]\nkind = "github"\n')
    assert _platform_findings(tmp_path, GITHUB_RUNNER) == []


def test_declared_forgejo_relay_is_info(tmp_path):
    _repo(tmp_path, '[platform]\nkind = "forgejo"\nhost = "forge.example"\n')
    assert _platform_findings(tmp_path, GITHUB_RUNNER) == [
        (
            "info",
            "[platform] forgejo at forge.example while GitHub Actions runs the automation:"
            " a relay, by declaration",
        )
    ]


def test_outside_actions_nothing_is_reported(tmp_path):
    _repo(tmp_path)
    assert _platform_findings(tmp_path, {}) == []


def test_the_process_environment_is_read_when_none_is_given(tmp_path, monkeypatch):
    _repo(tmp_path)
    for name, value in GITHUB_RUNNER.items():
        monkeypatch.setenv(name, value)
    assert ACTIONS_WARNING in [f.message for f in Finding.diagnose(root=tmp_path)]


def test_this_repository_is_clean_under_github_actions():
    root = Path(__file__).resolve().parents[3]
    assert _platform_findings(root, GITHUB_RUNNER) == []


def _origin(root: Path, url: str) -> None:
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text(f'[remote "origin"]\n\turl = {url}\n')


def _hosted_warnings(root: Path) -> list[str]:
    return [f.message for f in Finding.diagnose(root=root, env={}) if "origin is on" in f.message]


def test_an_undeclared_platform_on_a_hosted_origin_is_named(tmp_path):
    _repo(tmp_path)
    _origin(tmp_path, "git@github.com:o/r.git")
    assert _hosted_warnings(tmp_path) == [
        "origin is on github.com, a hosted forge, but .vibey-gh.toml declares no [platform]: "
        "vibey-gh will drive this repository as a self-hosted Forgejo (the sovereign default, "
        '8.b). Declare the forge it lives on, e.g. [platform] kind = "github".'
    ]


def test_a_repository_with_no_config_file_at_all_is_still_named(tmp_path):
    _origin(tmp_path, "https://gitlab.com/o/r.git")
    assert len(_hosted_warnings(tmp_path)) == 1


@pytest.mark.parametrize("kind", ["github", "forgejo"])
def test_a_declared_platform_is_not_warned_about(kind, tmp_path):
    _repo(tmp_path, f'[platform]\nkind = "{kind}"\n')
    _origin(tmp_path, "git@github.com:o/r.git")
    assert _hosted_warnings(tmp_path) == []


@pytest.mark.parametrize("url", ["git@forgejo.example:o/r.git", None])
def test_a_self_hosted_or_absent_origin_is_not_warned_about(url, tmp_path):
    _repo(tmp_path)
    if url:
        _origin(tmp_path, url)
    assert _hosted_warnings(tmp_path) == []


def test_the_hosted_hosts_are_configuration(tmp_path):
    _repo(tmp_path, '[platform]\nhosted_origin_hosts = ["git.corp.example"]\n')
    _origin(tmp_path, "git@git.corp.example:o/r.git")
    assert len(_hosted_warnings(tmp_path)) == 1
    (tmp_path / ".git" / "config").write_text('[remote "origin"]\n\turl = git@github.com:o/r\n')
    assert _hosted_warnings(tmp_path) == []
    # The new key is one the doctor knows, not a stray in the table.
    messages = [f.message for f in Finding.diagnose(root=tmp_path, env={})]
    assert not [m for m in messages if "hosted_origin_hosts" in m]


@pytest.mark.parametrize(
    "hosts",
    [("bad host",), ("",), ("a.example", "a.example"), ("https://a.example",)],
)
def test_hosted_origin_hosts_are_validated(hosts):
    with pytest.raises(ValueError, match="platform.hosted_origin_hosts"):
        PlatformConfig(hosted_origin_hosts=hosts)


def test_a_config_built_without_a_readable_file_reads_no_declaration(tmp_path):
    cfg = InfrastructureGhConfig.load_config(_repo(tmp_path))
    (tmp_path / ".vibey-gh.toml").write_text("not = = toml")
    _origin(tmp_path, "git@github.com:o/r.git")
    assert Finding._check_platform_declared(cfg, GitOriginReader()) == []


def test_a_config_already_aimed_at_another_forge_is_not_warned_about(tmp_path):
    cfg = InfrastructureGhConfig.load_config(_repo(tmp_path))
    _origin(tmp_path, "git@github.com:o/r.git")
    aimed = dataclasses.replace(cfg, platform=PlatformConfig(kind="github"))
    assert Finding._check_platform_declared(aimed, GitOriginReader()) == []
