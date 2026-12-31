# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for the vibey-gh automation.

The readiness gate and the version decision are the parts most worth testing: both were
originally shell, where every case had to be exercised by hand and one of them was wrong
for a week. Here they are ordinary functions with an ordinary table of cases.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from tests.fakes.gh_cli import StandIn
from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.check_result import CheckResult
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.pr_automation_config import PrAutomationConfig
from vibey.infrastructure.gh.services.action import Action
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.realign import Realign
from vibey.infrastructure.gh.services.report import Report
from vibey.infrastructure.gh.services.verdict import Verdict
from vibey.infrastructure.gh.services.versioning import Versioning

# --------------------------------------------------------------------------- helpers


def git(cwd: Path, *args: str) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    assert r.returncode == 0, r.stderr
    return r.stdout


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", ".")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "__init__.py").write_text('__version__ = "1.2.3"\n')
    (tmp_path / "manifest.json").write_text(json.dumps({"metadata": {"version": "1.2.3"}}) + "\n")
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "thing.md").write_text("hello\n")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def cfg_for(root: Path, **kw) -> GhConfig:
    base = dict(
        root=root,
        sources=("src/*.py",),
        version_files=("src/__init__.py", "manifest.json"),
        content_paths=("content/",),
        code_paths=("src/",),
    )
    base.update(kw)
    return GhConfig(**base)


def test_sources_deduplicate_overlapping_patterns(tmp_path):
    source = tmp_path / "module.py"
    source.write_text("pass\n")
    cfg = cfg_for(tmp_path, sources=("*.py", "module.py"))
    assert Report.sources(cfg) == [source]


# --------------------------------------------------------------------------- config


def test_defaults_apply_without_a_config_file(tmp_path):
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.header.startswith("# Made with ❤️ by [Vibey]")
    assert cfg.trailer_key == "Made-With"


def test_config_file_overrides_defaults(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[fingerprint]\ntext = "X"\ntrailer = "By: X"\nsources = ["a/*.py"]\n'
        '[branches]\nintegration = "trunk"\n'
    )
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.header == "# X"
    assert cfg.trailer_key == "By"
    assert cfg.sources == ("a/*.py",)
    assert cfg.integration_branch == "trunk"


@pytest.mark.parametrize(
    "given,expected",
    [
        ("app/claude", "claude"),
        ("claude[bot]", "claude"),
        ("app/github-actions", "github-actions"),
        ("adammatthewsteinberger", "adammatthewsteinberger"),
    ],
)
def test_bot_logins_normalise_to_one_spelling(given, expected):
    """gh writes `app/claude`; the rest of GitHub writes `claude[bot]`."""
    assert InfrastructureGhConfig.normalise_actor(given) == expected


# ---------------------------------------------------------------------- fingerprints


def test_header_is_detected_and_inserted(repo):
    cfg = cfg_for(repo)
    report = Report.check(cfg)
    assert [p.name for p in report.missing_header] == ["__init__.py"]

    Report.check(cfg, apply=True)
    assert Report.check(cfg).ok


def test_duplicate_header_is_detected_and_deduped(repo):
    cfg = cfg_for(repo)
    target = repo / "src" / "__init__.py"
    target.write_text(f"{cfg.header}\n{cfg.header}\n" + target.read_text())

    report = Report.check(cfg)
    assert [p.name for p in report.duplicate_header] == ["__init__.py"]
    assert not report.ok

    Report.check(cfg, apply=True)
    lines = target.read_text().splitlines()
    assert lines.count(cfg.header) == 1
    assert Report.check(cfg).ok


def test_has_header_reports_presence(repo):
    cfg = cfg_for(repo)
    target = repo / "src" / "__init__.py"
    assert not Report.has_header(target.read_text(), cfg)

    Report.check(cfg, apply=True)
    assert Report.has_header(target.read_text(), cfg)


def test_header_goes_after_a_shebang(repo):
    cfg = cfg_for(repo)
    target = repo / "src" / "__init__.py"
    target.write_text('#!/usr/bin/env python3\n__version__ = "1.2.3"\n')
    Report.check(cfg, apply=True)
    lines = target.read_text().splitlines()
    assert lines[0].startswith("#!")
    assert lines[1] == cfg.header


def test_missing_commit_trailer_is_reported(repo):
    cfg = cfg_for(repo)
    git(repo, "commit", "-q", "--allow-empty", "-m", "no trailer here")
    missing = Report.commits_missing_trailer("HEAD~1..HEAD", cfg)
    assert len(missing) == 1 and "no trailer here" in missing[0]

    git(repo, "commit", "-q", "--allow-empty", "-m", f"has one\n\n{cfg.trailer}")
    assert Report.commits_missing_trailer("HEAD~1..HEAD", cfg) == []


def test_conventional_commit_subject_validation_and_normalization():
    assert Report.conventional_subject("feat(cli): add repair command")
    assert Report.conventional_subject("fix!: reject unsafe branch deletion")
    assert not Report.conventional_subject("Add repair command")
    message = "Add repair command\n\nDetails\n\nMade-With: Vibey\n"
    assert Report.normalize_commit_message(message) == (
        "chore: Add repair command\n\nDetails\n\nMade-With: Vibey\n"
    )
    assert Report.normalize_commit_message("") == ""
    crlf = "Bad subject\r\nBody\r\nMade-With: Vibey\r\n"
    assert Report.normalize_commit_message(crlf) == (
        "chore: Bad subject\r\nBody\r\nMade-With: Vibey\r\n"
    )
    unicode_body = "Bad subject\nBody\u2028still body\n"
    assert Report.normalize_commit_message(unicode_body) == (
        "chore: Bad subject\nBody\u2028still body\n"
    )


def test_provenance_message_preserves_existing_trailer_and_empty_messages():
    cfg = GhConfig(root=Path.cwd())
    existing = f"fix: already valid\n\n{cfg.trailer}\n"
    assert Report.normalize_provenance_message(existing, cfg) == existing
    assert Report.normalize_provenance_message("", cfg) == ""


def test_nonconventional_commit_is_reported(repo):
    cfg = cfg_for(repo)
    git(repo, "commit", "-q", "--allow-empty", "-m", f"Not conventional\n\n{cfg.trailer}")
    invalid = Report.commits_with_invalid_subject("HEAD~1..HEAD", cfg)
    assert len(invalid) == 1 and "Not conventional" in invalid[0]
    with pytest.raises(RuntimeError, match="cannot read"):
        Report.commits_with_invalid_subject("missing-ref..HEAD", cfg)


def test_an_imported_history_is_not_this_branch_s_to_answer_for(repo):
    """Both commit gates walk the first-parent line only.

    A `git subtree add` without `--squash` attaches another repository's whole history as
    the merge's second parent. Those commits are admitted history, not authored work, and
    the only way to make them satisfy this repository's rules is to rewrite them — which
    changes the SHA the merge's `git-subtree-split` trailer records.
    """
    base = git(repo, "rev-parse", "HEAD").strip()

    # An unrelated history, exactly as an upstream repository would arrive: no trailer,
    # no Conventional Commits.
    git(repo, "checkout", "-q", "--orphan", "upstream")
    git(repo, "rm", "-rq", "--cached", ".")
    (repo / "vendored.txt").write_text("from somewhere else\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "Initial import of somebody else's code")
    upstream = git(repo, "rev-parse", "HEAD").strip()

    git(repo, "checkout", "-q", base)
    git(repo, "checkout", "-qb", "trunk")
    git(repo, "merge", "-q", "--no-ff", "--allow-unrelated-histories", upstream, "-m", "merged")
    git(repo, "commit", "-q", "--allow-empty", "-m", f"feat: ours\n\n{cfg_for(repo).trailer}")

    cfg = cfg_for(repo)
    rev_range = f"{base}..HEAD"
    assert Report.commits_missing_trailer(rev_range, cfg) == []
    assert Report.commits_with_invalid_subject(rev_range, cfg) == []

    # And the gate still sees what this branch actually authored.
    git(repo, "commit", "-q", "--allow-empty", "-m", "Ours, and wrong")
    assert len(Report.commits_missing_trailer(rev_range, cfg)) == 1
    assert len(Report.commits_with_invalid_subject(rev_range, cfg)) == 1


# ------------------------------------------------------------------------ versioning


@pytest.mark.parametrize(
    "version,level,expected",
    [
        ("1.2.3", "minor", "1.3.0"),
        ("1.2.3", "patch", "1.2.4"),
        ("2.17.0", "minor", "2.18.0"),
        ("1.2.3", "major", "2.0.0"),
        ("0.8.0", "major", "1.0.0"),
        ("2.17.4", "major", "3.0.0"),
    ],
)
def test_bump(version, level, expected):
    assert Versioning.bump(version, level) == expected


def test_read_version_from_python_and_json(repo):
    cfg = cfg_for(repo)
    assert Versioning.read_version(cfg) == "1.2.3"
    cfg_json = cfg_for(repo, version_files=("manifest.json",))
    assert Versioning.read_version(cfg_json) == "1.2.3"


def test_apply_version_writes_every_configured_file(repo):
    cfg = cfg_for(repo)
    Versioning.apply_version(cfg, "9.9.9")
    assert '__version__ = "9.9.9"' in (repo / "src" / "__init__.py").read_text()
    assert json.loads((repo / "manifest.json").read_text())["metadata"]["version"] == "9.9.9"


@pytest.mark.parametrize(
    "change,expected,note",
    [
        ("content", "1.3.0", "packaged content changed -> minor"),
        ("code", "1.2.4", "only internal code -> patch"),
        ("docs", None, "nothing an installed user receives -> none"),
        (None, None, "no changes at all -> none"),
    ],
)
def test_version_decision_table(repo, change, expected, note):
    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    if change == "content":
        (repo / "content" / "thing.md").write_text("changed\n")
    elif change == "code":
        (repo / "src" / "other.py").write_text("x = 1\n")
    elif change == "docs":
        (repo / "README.md").write_text("docs\n")
    if change:
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", change)

    new, why = Versioning.decide(cfg, "base")
    assert new == expected, f"{note}: got {new} ({why})"


def test_stamping_the_fingerprint_is_not_a_release(repo):
    """Observed on a live adoption: 181 files gained the header and nothing else, and the
    repository was bumped 0.4.1 -> 0.5.0 for a diff made entirely of comments. The header
    is the one change this tool can prove is inert -- it writes it, knows its exact text,
    and enforces it byte-for-byte -- so it must never manufacture a release by itself."""
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    for path in (repo / "content" / "thing.md", repo / "src" / "__init__.py"):
        path.write_text(f"# {InfrastructureGhConfig.DEFAULT_TEXT}\n" + path.read_text())
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "stamp")
    new, why = Versioning.decide(cfg, "base")
    assert new is None
    assert "provenance" in why and "2 file(s)" in why


def test_a_real_change_beside_the_header_still_counts(repo):
    """The discount is per file and only for files whose ENTIRE diff is the header. A file
    that gained the header and a real line contains a real change; and a header-only file
    must not shield a genuine change elsewhere from classification."""
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    stamped = repo / "content" / "thing.md"
    stamped.write_text(f"# {InfrastructureGhConfig.DEFAULT_TEXT}\n" + stamped.read_text())
    (repo / "src" / "other.py").write_text("x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "stamp plus code")
    new, why = Versioning.decide(cfg, "base")
    # The content file is discounted (header only); the code file is real -> patch, not
    # the minor that counting the stamped content file would have produced.
    assert new == "1.2.4", why


def test_header_plus_content_in_one_file_is_still_content(repo):
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    f = repo / "content" / "thing.md"
    f.write_text(f"# {InfrastructureGhConfig.DEFAULT_TEXT}\nreal new words\n" + f.read_text())
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "stamp and change")
    new, why = Versioning.decide(cfg, "base")
    assert new == "1.3.0", why


@pytest.mark.parametrize(
    "message,expected,note",
    [
        ("feat!: drop the old flag", "2.0.0", "`!` on the subject -> major"),
        ("feat: x\n\nBREAKING-CHANGE: the old flag is gone", "2.0.0", "hyphen footer"),
        ("feat: x\n\nBREAKING CHANGE: the old flag is gone", "2.0.0", "space footer"),
        ("feat: x", "1.3.0", "no marker -> the minor it would have been"),
    ],
)
def test_a_declared_break_escalates_the_derived_level(repo, message, expected, note):
    """Both spellings the spec allows, and the `!` — read from flatten, not respelled."""
    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    (repo / "content" / "thing.md").write_text("changed\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)
    new, why = Versioning.decide(cfg, "base")
    assert new == expected, f"{note}: got {new} ({why})"


def test_a_break_is_found_in_a_later_commit_than_the_first(repo):
    """The loss `_breaking_footers` records, in the deriver: a range routinely breaks
    something after its first commit, and reading only the first turns a major into a
    minor — the direction nobody notices until it is published."""
    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    (repo / "content" / "thing.md").write_text("changed\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "feat: the ordinary one")
    (repo / "content" / "other.md").write_text("more\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "fix!: and then the breaking one")
    new, why = Versioning.decide(cfg, "base")
    assert new == "2.0.0", why
    assert "fix!: and then the breaking one" in why


def test_a_break_over_a_patch_is_still_a_major(repo):
    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    (repo / "src" / "other.py").write_text("x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "refactor!: rename the entry point")
    new, why = Versioning.decide(cfg, "base")
    assert new == "2.0.0", why


def test_a_break_that_reaches_no_installed_user_releases_nothing(repo):
    """MAJOR escalates a decision; it never creates one. Saying BREAKING-CHANGE over a
    docs-only diff would assert an incompatibility in an interface nobody installed."""
    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    (repo / "README.md").write_text("docs\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "docs!: reword the readme\n\nBREAKING-CHANGE: nope")
    new, why = Versioning.decide(cfg, "base")
    assert new is None, why


def test_breaking_prose_is_not_a_breaking_footer(repo):
    """A footer is a whole line. `This is not a BREAKING-CHANGE: really` is prose."""
    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    (repo / "content" / "thing.md").write_text("changed\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "feat: x\n\nthis is not a BREAKING-CHANGE: really")
    new, why = Versioning.decide(cfg, "base")
    assert new == "1.3.0", why


@pytest.mark.parametrize(
    "version,level,cap,expected",
    [
        ("0.8.0", "major", 0, "0.9.0"),
        ("0.8.0", "major", 1, "1.0.0"),
        ("1.2.3", "major", 1, "1.3.0"),
        ("1.2.3", "major", 2, "2.0.0"),
        ("3.1.0", "major", 0, "3.2.0"),
        ("0.8.0", "major", None, "1.0.0"),
        ("0.8.0", "minor", 0, "0.9.0"),
        ("0.8.4", "patch", 0, "0.8.5"),
    ],
)
def test_bump_caps_a_major_at_max_major(version, level, cap, expected):
    assert Versioning.bump(version, level, cap) == expected


def _break_in_content(repo, message="feat!: drop the old flag"):
    git(repo, "branch", "-q", "base")
    (repo / "content" / "thing.md").write_text("changed\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


def test_a_breaking_change_at_the_cap_bumps_the_minor(repo):
    """1.2.3 under max_major = 1: the break would reach 2.0.0, so it is a minor instead."""
    cfg = cfg_for(repo, max_major=1)
    _break_in_content(repo)
    new, _ = Versioning.decide(cfg, "base")
    assert new == "1.3.0"


def test_a_breaking_patch_at_the_cap_bumps_the_minor(repo):
    cfg = cfg_for(repo, max_major=1)
    git(repo, "branch", "-q", "base")
    (repo / "src" / "other.py").write_text("x = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "refactor!: rename the entry point")
    new, _ = Versioning.decide(cfg, "base")
    assert new == "1.3.0"


def test_max_major_unset_keeps_a_breaking_change_major(repo):
    cfg = cfg_for(repo)
    assert cfg.max_major is None
    _break_in_content(repo)
    new, why = Versioning.decide(cfg, "base")
    assert new == "2.0.0"
    assert "capped" not in why


def test_the_reason_names_the_cap(repo):
    cfg = cfg_for(repo, max_major=1)
    _break_in_content(repo)
    _, why = Versioning.decide(cfg, "base")
    assert (
        "the range declares a break (capped to a minor: [version] max_major = 1): "
        "feat!: drop the old flag"
    ) in why


def test_max_major_one_allows_one_zero_zero_but_caps_two(repo):
    cfg = cfg_for(repo, max_major=2)
    _break_in_content(repo)
    assert Versioning.decide(cfg, "base")[0] == "2.0.0"
    cfg = cfg_for(repo, max_major=1)
    new, why = Versioning.decide(cfg, "base")
    assert new == "1.3.0" and "max_major = 1" in why
    # a pre-1.0 tree may still reach 1.0.0 under max_major = 1
    assert Versioning.bump("0.8.0", "major", 1) == "1.0.0"


def test_an_allowed_break_is_not_described_as_capped(repo):
    cfg = cfg_for(repo, max_major=5)
    _break_in_content(repo)
    new, why = Versioning.decide(cfg, "base")
    assert new == "2.0.0" and "capped" not in why


def test_a_staged_minor_followed_by_a_break_is_not_raised_past_the_cap(repo):
    """The #393 escalation of a staged bump honours the cap too: under max_major = 1 the
    range owes only the minor already staged, so it is kept rather than raised."""
    cfg = cfg_for(repo, max_major=1)
    _break_in_content(repo)
    Versioning.apply_version(cfg, "1.3.0")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "chore: stage the bump")
    new, why = Versioning.decide(cfg, "base")
    assert new is None and "deliberate bump" in why
    uncapped = cfg_for(repo)
    new, why = Versioning.decide(uncapped, "base")
    assert new == "2.0.0" and "staged 1.3.0 raised to 2.0.0" in why


def _stage(repo, cfg, version):
    Versioning.apply_version(cfg, version, regenerate=False)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", f"chore: stage {version}")


def test_a_renumber_under_the_cap_is_kept_not_raised_back_over_it(repo):
    """Released 4.6.0, staged 0.3.0, cap 0, a break in the range. Classified against the
    released number the range owes 4.7.0, which is above 0.3.0 -- so the old escalation
    raised the staged version straight back over the ceiling. The renumber is kept."""
    cfg = cfg_for(repo, max_major=0)
    _stage(repo, cfg, "4.6.0")
    _break_in_content(repo, "feat(cli)!: print the versions on --version")
    _stage(repo, cfg, "0.3.0")
    new, why = Versioning.decide(cfg, "base")
    assert new is None, why
    assert "deliberate bump" in why
    assert "renumber under [version] max_major = 0" in why
    assert "4.6.0 is above the cap" in why
    owed, why = Versioning.owed_at(cfg, "base", "HEAD")
    assert owed is None and "renumber" in why


def test_a_version_already_above_the_cap_is_refused_not_bumped(repo):
    """Released and working both 4.6.0 under cap 0: any level bumped from 4.6.0 keeps the
    major 4, so the deriver refuses rather than answering a version above the cap."""
    cfg = cfg_for(repo, max_major=0)
    _stage(repo, cfg, "4.6.0")
    _break_in_content(repo)
    new, why = Versioning.decide(cfg, "base")
    assert new is None
    assert why == (
        "4.6.0 is above [version] max_major = 0; refusing to derive a version from it — "
        "renumber to a major of 0 or less, or raise the cap"
    )
    assert Versioning.owed_at(cfg, "base", "HEAD") == (None, why)


def test_a_staged_version_above_the_cap_is_refused_not_kept(repo):
    """A hand-written 1.0.0 under cap 0 is not a deliberate bump this module may keep."""
    cfg = cfg_for(repo, max_major=0)
    _stage(repo, cfg, "0.3.0")
    _break_in_content(repo)
    _stage(repo, cfg, "1.0.0")
    new, why = Versioning.decide(cfg, "base")
    assert new is None
    assert why.startswith("1.0.0 is above [version] max_major = 0; refusing to derive")


def test_an_unreadable_staged_version_beside_an_over_cap_release_is_left_alone(repo):
    cfg = cfg_for(repo, max_major=0)
    _stage(repo, cfg, "4.6.0")
    _break_in_content(repo)
    _stage(repo, cfg, "next")
    new, why = Versioning.decide(cfg, "base")
    assert new is None and "renumber" in why


def test_the_renumber_rules_are_off_without_a_cap(repo):
    """Unset, the cap changes nothing: the same 4.6.0 -> 0.3.0 range with a break is
    raised to the major it owes against the released version, exactly as before."""
    cfg = cfg_for(repo)
    _stage(repo, cfg, "4.6.0")
    _break_in_content(repo)
    _stage(repo, cfg, "0.3.0")
    new, why = Versioning.decide(cfg, "base")
    assert new == "5.0.0" and "staged 0.3.0 raised to 5.0.0" in why


@pytest.mark.parametrize(
    "version,cap,expected",
    [
        ("4.6.0", 0, True),
        ("0.3.0", 0, False),
        ("1.0.0", 0, True),
        ("1.0.0", 1, False),
        ("4.6.0", None, False),
        ("next", 0, False),
    ],
)
def test_exceeds_cap(version, cap, expected):
    assert Versioning.exceeds_cap(version, cap) is expected


def test_a_deliberate_bump_is_never_doubled(repo):
    """Someone bumped by hand in a pull request; the automation must leave it alone."""
    cfg = cfg_for(repo)
    git(repo, "branch", "-q", "base")
    (repo / "content" / "thing.md").write_text("changed\n")
    Versioning.apply_version(cfg, "5.0.0")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "manual bump")
    new, why = Versioning.decide(cfg, "base")
    assert new is None and "deliberate bump" in why


def test_dev_version_is_pep440_and_ordered(repo):
    cfg = cfg_for(repo)
    assert Versioning.dev_version(cfg, "42") == "1.2.3.dev42"
    assert Versioning.dev_version(cfg, "build-7") == "1.2.3.dev7"


# ----------------------------------------------------------------------- merge train


def _pr(**kw):
    pr = dict(
        number=1,
        title="t",
        isDraft=False,
        mergeable="MERGEABLE",
        reviewDecision=None,
        statusCheckRollup=[{"status": "COMPLETED", "conclusion": "SUCCESS"}],
        author={"login": "owner"},
    )
    pr.update(kw)
    return pr


@pytest.mark.parametrize(
    "pr,ready,fragment",
    [
        (_pr(), True, None),
        (_pr(author={"login": "app/claude"}), True, None),
        (_pr(author={"login": "claude[bot]"}), True, None),
        (_pr(isDraft=True), False, "draft"),
        (_pr(mergeable="CONFLICTING"), False, "conflicts"),
        (_pr(reviewDecision="CHANGES_REQUESTED"), False, "changes requested"),
        (
            _pr(statusCheckRollup=[{"status": "IN_PROGRESS", "conclusion": None}]),
            False,
            "still running",
        ),
        (
            _pr(statusCheckRollup=[{"status": "COMPLETED", "conclusion": "FAILURE"}]),
            False,
            "failing",
        ),
        (_pr(statusCheckRollup=[]), True, None),
        (_pr(author={"login": "outsider"}), False, "needs a human merge"),
        # An approval does not admit a stranger either (ADR-0053): the approving review
        # may itself be a delegated robot's, and the train merges unattended.
        (_pr(author={"login": "outsider"}, reviewDecision="APPROVED"), False, "trusted_authors"),
    ],
)
def test_readiness_gate(tmp_path, pr, ready, fragment):
    cfg = cfg_for(
        tmp_path,
        owner="owner",
        trusted_authors=("owner", "claude[bot]", "github-actions[bot]"),
        pr_automation=PrAutomationConfig(enabled=False),
    )
    verdict = Verdict.judge(pr, cfg)
    assert verdict.ready is ready
    if fragment:
        assert fragment in verdict.reason


@pytest.mark.parametrize(
    "pr,restackable",
    [
        # The two states a local merge forward can clear, and nothing else.
        (_pr(mergeable="CONFLICTING"), True),
        (_pr(mergeStateStatus="BEHIND"), True),
        (_pr(isDraft=True), False),
        (_pr(reviewDecision="CHANGES_REQUESTED"), False),
        (_pr(statusCheckRollup=[{"status": "COMPLETED", "conclusion": "FAILURE"}]), False),
        (_pr(), False),
        # A fork's head belongs to somebody else's repository. GitHub's own update-branch
        # may move it forward; this automation may not push to it, and saying so here
        # keeps the refusal out of the code that acts on the flag.
        (_pr(mergeable="CONFLICTING", isCrossRepository=True), False),
        (_pr(mergeStateStatus="BEHIND", isCrossRepository=True), False),
    ],
)
def test_only_a_conflicting_or_behind_head_is_the_trains_to_clear(tmp_path, pr, restackable):
    """`restackable` is what lets the train fix the obstacle it manufactured itself: each
    merge leaves the next pull request behind the branch that just moved. A draft or a red
    build is not in that class -- merging the base forward would not make it mergeable,
    and pushing a commit to say so is noise on somebody's branch."""
    cfg = cfg_for(
        tmp_path,
        owner="owner",
        trusted_authors=("owner",),
        pr_automation=PrAutomationConfig(enabled=False),
    )
    assert Verdict.judge(pr, cfg).restackable is restackable


def test_merge_train_ignores_internal_draft_gate_after_public_gate_passes(tmp_path):
    cfg = cfg_for(
        tmp_path,
        owner="owner",
        trusted_authors=("owner",),
        pr_automation=PrAutomationConfig(enabled=True),
    )
    pr = _pr(
        statusCheckRollup=[
            {"name": "gate", "status": "COMPLETED", "conclusion": "FAILURE"},
            {
                "name": "PR evaluate / gate",
                "status": "COMPLETED",
                "conclusion": "FAILURE",
            },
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
            {"name": "CI", "status": "COMPLETED", "conclusion": "SUCCESS"},
        ]
    )
    assert Verdict.judge(pr, cfg).ready


def test_pull_request_recovers_fresh_exact_head_gate():
    forge = RecordingForge(
        change_request_facts=(_pr(headRefOid="abc", statusCheckRollup=[]), ""),
        get_check_results=(
            tuple(CheckResult(gate, "abc", "success") for gate in Verdict.GATES),
            "",
        ),
    )
    pr = Verdict.pull_request(1, forge=forge)
    assert pr["statusCheckRollup"][-1]["conclusion"] == "SUCCESS"
    assert ("get_check_results", "abc") in forge.calls


def test_exact_head_gate_lookup_returns_early_when_both_gates_are_already_present():
    forge = RecordingForge()
    both = {
        "statusCheckRollup": [
            {"name": "PR evaluate / gate", "status": "COMPLETED", "conclusion": "SUCCESS"},
            {"name": "PR review / gate", "status": "COMPLETED", "conclusion": "SUCCESS"},
        ],
        "headRefOid": "x",
    }
    Verdict._include_exact_head_gate(both, forge)
    assert forge.calls == [], "both gates present: no exact-head read should be needed"
    assert len(both["statusCheckRollup"]) == 2


def test_exact_head_gate_lookup_skips_existing_missing_sha_and_nonpassing():
    forge = RecordingForge(
        get_check_results=((CheckResult("PR evaluate / gate", "x", "failure"),), "")
    )
    existing = {"statusCheckRollup": [{"name": "PR evaluate / gate"}], "headRefOid": "x"}
    Verdict._include_exact_head_gate(existing, forge)
    Verdict._include_exact_head_gate({"statusCheckRollup": []}, forge)
    failing = {"statusCheckRollup": [], "headRefOid": "x"}
    Verdict._include_exact_head_gate(failing, forge)
    assert failing["statusCheckRollup"] == []


def test_open_pull_requests_reuses_exact_head_lookup(tmp_path):
    forge = RecordingForge(
        open_change_request_numbers=((2,), ""),
        change_request_facts=({"number": 2}, ""),
        get_check_results=((), ""),
    )
    assert Verdict.open_pull_requests(cfg_for(tmp_path), forge=forge) == [
        {"number": 2, "statusCheckRollup": []}
    ]


# -------------------------------------------------------------------------- install


def test_install_places_hooks_and_reports_missing(repo):
    cfg = cfg_for(repo)
    ok, problems = Action.installed(cfg, local=False)
    assert not ok and any("commit-msg" in p for p in problems)

    Action.install(cfg, hooks_path=False)
    ok, problems = Action.installed(cfg, local=False)
    assert ok, problems
    assert (repo / ".githooks" / "pre-push").exists()


def test_install_hooks_only_replaces_an_old_hook_and_leaves_the_rest(repo):
    """An old pre-push refused every push, and reinstalling rewrote pinned workflows too."""
    cfg = cfg_for(repo)
    Action.install(cfg, hooks_path=False)
    hook = repo / ".githooks" / "pre-push"
    hook.write_text("#!/bin/sh\n# Installed by `vibey-gh install`\nvibey-gh check\n")
    pinned = next((repo / ".github" / "workflows").iterdir())
    pinned.write_text("pinned by hand\n")

    actions = Action.install(cfg, hooks_path=False, hooks_only=True)

    assert {a.hook for a in actions} <= {"commit-msg", "pre-push", "vibey-gh.self-source"}
    assert any(a.hook == "pre-push" and a.outcome == "updated" for a in actions)
    assert "check --quiet" in hook.read_text()
    assert pinned.read_text() == "pinned by hand\n"


def test_install_chains_an_existing_hook_instead_of_discarding_it(repo):
    cfg = cfg_for(repo)
    hooks = repo / ".githooks"
    hooks.mkdir()
    (hooks / "pre-push").write_text("#!/bin/sh\necho someone elses check\n")

    actions = Action.install(cfg, hooks_path=False)
    assert any(a.hook == "pre-push" and a.outcome == "chained" for a in actions)
    assert "someone elses check" in (hooks / "pre-push.local").read_text()
    assert "vibey-gh" in (hooks / "pre-push").read_text()


def test_ci_mode_ignores_local_hooks_path(repo):
    """core.hooksPath is per-clone config no runner can satisfy; the FILES still count."""
    cfg = cfg_for(repo)
    Action.install(cfg, hooks_path=False)
    assert Action.installed(cfg, local=False)[0] is True
    assert Action.installed(cfg, local=True)[0] is False


# --------------------------------------------------------------------------- realign


def test_realign_refuses_when_the_branches_differ(repo):
    cfg = cfg_for(repo, integration_branch="develop", release_branch="main")

    def git(c, *a):
        return subprocess.CompletedProcess(a, 1 if a[0] == "diff" else 0, "", "")

    changed, message = StandIn.over(Realign, _git=git).realign(cfg)
    assert changed is False and "left untouched" in message


# ------------------------------------------------------------------------------ cli


def test_cli_check_reports_failure_then_success(repo, monkeypatch, capsys):
    (repo / ".vibey-gh.toml").write_text(
        '[fingerprint]\nsources = ["src/*.py"]\n[documentation]\nenabled=false\n'
    )
    monkeypatch.chdir(repo)
    assert Cli.main(["check", "--ci"]) == 1
    Action.install(InfrastructureGhConfig.load_config(repo), hooks_path=False)
    assert Cli.main(["check", "--ci", "--apply"]) == 0


def test_one_repository_can_derive_a_second_distributions_version(repo, monkeypatch, capsys):
    """A monorepo publishes several distributions; one .vibey-gh.toml holds one version
    line. `--config` supplies a second, without moving the root.

    The paths stay repository-root-relative on purpose: the deriver asks git for them with
    `git show <rev>:<path>`, which resolves only from the top of the tree. A config whose
    paths were relative to the subtree would silently read the wrong pyproject.
    """
    (repo / ".vibey-gh.toml").write_text(
        '[version]\nfiles = ["src/__init__.py"]\ncontent_paths = ["content/"]\n'
    )
    (repo / "tool").mkdir()
    (repo / "tool" / "__init__.py").write_text('__version__ = "9.9.9"\n')
    (repo / ".vibey-gh.d").mkdir()
    (repo / ".vibey-gh.d" / "tool.toml").write_text(
        '[version]\nfiles = ["tool/__init__.py"]\ncontent_paths = ["tool/"]\n'
    )
    monkeypatch.chdir(repo)

    primary = InfrastructureGhConfig.load_config()
    alternate = InfrastructureGhConfig.load_config(config=Path(".vibey-gh.d/tool.toml"))
    assert primary.version_files == ("src/__init__.py",)
    assert alternate.version_files == ("tool/__init__.py",)
    # The root did NOT move. That is the whole distinction.
    assert alternate.root == primary.root == repo

    assert Cli.main(["version", "--config", ".vibey-gh.d/tool.toml", "--since", "HEAD"]) == 0

    with pytest.raises(FileNotFoundError, match="no such configuration"):
        InfrastructureGhConfig.load_config(config=Path(".vibey-gh.d/absent.toml"))


def test_cli_prints_the_trailer(repo, monkeypatch, capsys):
    monkeypatch.chdir(repo)
    Cli.main(["trailer-key"])
    assert capsys.readouterr().out.strip() == "Made-With"


def test_the_train_ignores_pr_automations_own_superseded_jobs():
    """A superseded PR-automation run leaves CANCELLED check runs for every job it did not
    finish. Those are this automation's own bookkeeping, not evidence about the change, and
    the gate already excludes them — the train excluding only `gate` meant it counted them
    as failures and skipped a pull request the gate had certified green.
    """
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.verdict import Verdict

    cfg = GhConfig(root=Path("."), owner="owner", trusted_authors=("owner",))
    leftovers = [
        {"name": name, "status": "COMPLETED", "conclusion": "CANCELLED"}
        for name in (
            "Resolve merge conflicts",
            "Mirror fork for safe repair",
            "Repair failed scans or review findings",
            "Escalate exhausted repair lineage",
            "Local review fallback",
            "Exact-head code and documentation review",
            "Evaluate current head",
        )
    ]
    gate = {
        "name": "PR review / gate",
        "status": "COMPLETED",
        "conclusion": "SUCCESS",
    }
    scan_gate = {
        "name": "PR evaluate / gate",
        "status": "COMPLETED",
        "conclusion": "SUCCESS",
    }
    real = {"name": "CI", "status": "COMPLETED", "conclusion": "SUCCESS"}

    verdict = Verdict.judge(_pr(statusCheckRollup=[*leftovers, scan_gate, gate, real]), cfg)
    assert verdict.ready, verdict.reason


def test_the_train_still_requires_the_gates_it_excludes_from_the_policy_set():
    """Excluding `PR evaluate / gate` and `PR review / gate` from the failure count must
    not stop them being REQUIRED: the readiness check reads the unfiltered rollup for
    exactly that reason. A change that loses this distinction would merge pull requests
    the gates never certified.
    """
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.verdict import Verdict

    cfg = GhConfig(root=Path("."), owner="owner", trusted_authors=("owner",))
    real = {"name": "CI", "status": "COMPLETED", "conclusion": "SUCCESS"}

    verdict = Verdict.judge(_pr(statusCheckRollup=[real]), cfg)
    assert not verdict.ready
    assert "gates have not passed" in (verdict.reason or "")


def test_a_superseded_header_is_replaced_not_stacked(repo):
    """The 770-file incident, encoded. `--apply` used to only insert the current header,
    so a fingerprint-text change left the old line behind underneath the new one and
    `check` reported ok. Now the old line is recognised and REPLACED in place."""
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
    from vibey.infrastructure.gh.services.report import Report

    cfg = cfg_for(repo)
    src = repo / "src" / "stamped.py"
    src.write_text(f"# {InfrastructureGhConfig.DEFAULT_SUPERSEDED_TEXTS[0]}\nx = 1\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "old stamp")

    report = Report.check(cfg)
    assert src in report.superseded_header and not report.ok

    Report.check(cfg, apply=True)
    text = src.read_text()
    assert text.startswith(cfg.header + "\n")
    assert InfrastructureGhConfig.DEFAULT_SUPERSEDED_TEXTS[0] not in text
    assert text.count("Made with") == 1
    assert Report.check(cfg).ok


def test_an_already_stacked_pair_collapses_to_one(repo):
    """A file that already suffered the stacking bug — current header above a superseded
    one — comes out of `--apply` with exactly the current header."""
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
    from vibey.infrastructure.gh.services.report import Report

    cfg = cfg_for(repo)
    src = repo / "src" / "stacked.py"
    src.write_text(f"{cfg.header}\n# {InfrastructureGhConfig.DEFAULT_SUPERSEDED_TEXTS[1]}\nx = 1\n")
    Report.check(cfg, apply=True)
    text = src.read_text()
    assert text == f"{cfg.header}\nx = 1\n"


def test_a_text_migration_is_not_a_release(repo):
    """Replacing the old header with the new one — the whole-family migration — must be
    discounted exactly like a fresh stamp: minus-old plus-new, both provenance lines."""
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    cfg = cfg_for(repo)
    f = repo / "content" / "thing.md"
    f.write_text(f"# {InfrastructureGhConfig.DEFAULT_SUPERSEDED_TEXTS[0]}\nhello\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "old stamp")
    git(repo, "branch", "-q", "base")
    f.write_text(f"# {InfrastructureGhConfig.DEFAULT_TEXT}\nhello\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "migrate stamp")
    new, why = Versioning.decide(cfg, "base")
    assert new is None
    assert "provenance" in why


def test_seo_configuration_survives_the_loader(tmp_path):
    """The dataclass gaining fields is not the same as the loader reading them — this
    exact gap shipped a green render with every SEO value silently defaulted."""
    from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

    (tmp_path / ".vibey-gh.toml").write_text(
        '[documentation]\nfavicon = "🔧"\nauthor = "A"\nkeywords = ["k1", "k2"]\n'
        'og_image = "https://x/i.png"\ntwitter_site = "@t"\ntwitter_creator = "@c"\n'
        'theme_color = "#fff"\nlocale = "fr_FR"\n'
    )
    d = InfrastructureGhConfig.load_config(tmp_path).documentation
    assert (d.favicon, d.author, d.keywords) == ("🔧", "A", ("k1", "k2"))
    assert (d.og_image, d.twitter_site, d.twitter_creator) == ("https://x/i.png", "@t", "@c")
    assert (d.theme_color, d.locale) == ("#fff", "fr_FR")
