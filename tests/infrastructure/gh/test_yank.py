# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Reporting which releases a publish supersedes.

This module used to claim it could yank them. It could not: PyPI exposes no API for
yanking, and every test here mocked the wire, so 100% coverage said nothing about whether
the request was even a real one. `test_the_index_still_has_no_yank_api` is the test that
would have caught it, and it talks to the network on purpose.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import urllib
import urllib.error
from pathlib import Path

import pytest

from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.yank_config import YankConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.superseded_report import SupersededReport


def _cfg(**kw) -> GhConfig:
    return GhConfig(root=Path("."), yank=YankConfig(**kw))


def test_it_is_off_on_both_indexes_by_default():
    default = YankConfig()
    assert default.pypi is False
    assert default.testpypi is False


@pytest.mark.parametrize("index", [SupersededReport.PYPI, SupersededReport.TESTPYPI])
def test_disabled_reports_nothing(index):
    report = SupersededReport.report_superseded(_cfg(), index, "pkg", "1.2.0")
    assert report.superseded == ()
    assert report.skipped == ("disabled",)


def test_the_version_just_published_is_never_listed():
    """It must never appear in a list of things to yank, however ordering behaves."""
    assert "1.2.0" not in SupersededReport.supersede(["1.0.0", "1.1.0", "1.2.0"], "1.2.0", keep=0)


def test_keep_preserves_a_rollback_target():
    versions = ["1.0.0", "1.1.0", "1.2.0", "1.3.0"]
    assert SupersededReport.supersede(versions, "1.3.0", keep=0) == ["1.2.0", "1.1.0", "1.0.0"]
    assert SupersededReport.supersede(versions, "1.3.0", keep=1) == ["1.1.0", "1.0.0"]
    assert SupersededReport.supersede(versions, "1.3.0", keep=99) == []


def test_newer_releases_are_never_listed():
    """A version above the published one is not superseded by it."""
    assert SupersededReport.supersede(["1.0.0", "2.0.0", "3.0.0"], "2.0.0", keep=0) == ["1.0.0"]


def test_a_dev_build_is_superseded_by_its_own_release():
    assert SupersededReport.order("1.2.0.dev5") < SupersededReport.order("1.2.0")
    versions = ["1.2.0.dev4", "1.2.0.dev5", "1.2.0"]
    assert SupersededReport.supersede(versions, "1.2.0", keep=0) == ["1.2.0.dev5", "1.2.0.dev4"]


@pytest.mark.parametrize(
    "version",
    [
        "1.0",
        "1.0.0.0",
        "1!1.0.0",
        "1.0.0+local",
        "1.0.0rc1",
        "not-a-version",
        "",
        "1.2.0.devX",
        "1.2.0.dev",
    ],
)
def test_an_unparseable_version_is_left_out(version):
    """Half a PEP 440 parser mis-orders these silently, which here means naming a good
    release in a list of things to yank."""
    assert SupersededReport.order(version) is None
    assert SupersededReport.supersede([version], "9.9.9", keep=0) == []


def test_an_unparseable_current_version_reports_nothing():
    assert SupersededReport.supersede(["1.0.0", "2.0.0"], "not-a-version", keep=0) == []


def _index(monkeypatch, payload: dict) -> None:
    class _Response:
        def __init__(self) -> None:
            self._body = json.dumps(payload).encode()

        def read(self) -> bytes:
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _Response())


def test_releases_already_fully_yanked_are_not_listed_again(monkeypatch):
    _index(
        monkeypatch,
        {
            "releases": {
                "1.0.0": [{"yanked": True}],
                "1.1.0": [{"yanked": False}],
                "1.2.0": [{"yanked": False}],
                "1.3.0": [],
            }
        },
    )
    assert sorted(SupersededReport.released_versions(SupersededReport.PYPI, "pkg")) == [
        "1.1.0",
        "1.2.0",
    ]


def test_an_unknown_project_has_no_releases(monkeypatch):
    def raise404(*a, **k):
        raise urllib.error.HTTPError("u", 404, "Not Found", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr(urllib.request, "urlopen", raise404)
    assert SupersededReport.released_versions(SupersededReport.PYPI, "nope") == []


def test_a_non_404_index_error_is_not_swallowed(monkeypatch):
    """A 404 means "no such project", a real answer. A 500 is not, and treating it as "no
    releases" would report success having looked at nothing."""

    def raise500(*a, **k):
        raise urllib.error.HTTPError("u", 500, "Server Error", {}, None)  # type: ignore[arg-type]

    monkeypatch.setattr(urllib.request, "urlopen", raise500)
    with pytest.raises(urllib.error.HTTPError):
        SupersededReport.released_versions(SupersededReport.PYPI, "pkg")


def test_an_unreachable_index_never_fails_the_release(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    report = SupersededReport.report_superseded(
        _cfg(pypi=True), SupersededReport.PYPI, "pkg", "1.2.0"
    )
    assert not report.ok
    assert report.superseded == ()


def test_nothing_superseded_is_reported_as_such(monkeypatch):
    _index(monkeypatch, {"releases": {"1.2.0": [{"yanked": False}]}})
    report = SupersededReport.report_superseded(
        _cfg(pypi=True), SupersededReport.PYPI, "pkg", "1.2.0"
    )
    assert report.skipped == ("nothing superseded",)


def test_the_report_names_where_a_human_can_act_on_it(monkeypatch):
    """The list is only useful with the page that can action it, since nothing else can."""
    _index(
        monkeypatch,
        {
            "releases": {
                "1.0.0": [{"yanked": False}],
                "1.1.0": [{"yanked": False}],
                "1.2.0": [{"yanked": False}],
            }
        },
    )
    report = SupersededReport.report_superseded(
        _cfg(pypi=True), SupersededReport.PYPI, "pkg", "1.2.0"
    )
    assert report.superseded == ("1.1.0", "1.0.0")
    assert report.manage_url == "https://pypi.org/manage/project/pkg/releases/"


def test_keep_must_not_be_negative():
    with pytest.raises(ValueError, match="keep"):
        YankConfig(keep=-1)


def test_the_cli_prints_the_list_and_never_fails_the_release(monkeypatch, capsys):
    from vibey.cli.gh.services.cli import Cli

    monkeypatch.setattr(
        SupersededReport,
        "report_superseded",
        lambda *a, **k: SupersededReport(
            "pypi", superseded=("1.0.0",), problems=("boom",), manage_url="https://example/manage"
        ),
    )
    code = Cli.main(
        ["report-superseded", "--index", "pypi", "--project", "p", "--version", "1.1.0"]
    )
    out = capsys.readouterr()
    assert code == 0
    assert "1.0.0" in out.out
    assert "https://example/manage" in out.out
    assert "boom" in out.err


def test_the_cli_reports_a_skip(monkeypatch, capsys):
    from vibey.cli.gh.services.cli import Cli

    monkeypatch.setattr(
        SupersededReport,
        "report_superseded",
        lambda *a, **k: SupersededReport("pypi", skipped=("disabled",)),
    )
    assert (
        Cli.main(["report-superseded", "--index", "pypi", "--project", "p", "--version", "1.1.0"])
        == 0
    )
    assert "disabled" in capsys.readouterr().out


@pytest.mark.network
@pytest.mark.parametrize(
    "url", ["https://test.pypi.org/legacy/", "https://upload.pypi.org/legacy/"]
)
def test_the_index_still_has_no_yank_api(url):
    """The test that was missing, and the reason a shipped feature could not work.

    An earlier version POSTed `:action=yank` here and every test mocked the wire, so the
    suite was green against a request the endpoint has never accepted. The distinction is
    the whole point: a RECOGNISED action reaches authentication and answers 403 on bad
    credentials, while `yank` answers 405 -- the action does not exist, and no token helps.

    If this ever starts failing, PyPI has shipped
    https://github.com/pypi/warehouse/issues/12708 and yanking can be automated for real.
    """
    import subprocess

    def status(action: str) -> str:
        result = subprocess.run(
            [
                "curl",
                "-sS",
                "-o",
                "/dev/null",
                "-w",
                "%{http_code}",
                "-X",
                "POST",
                "-F",
                f":action={action}",
                "-F",
                "name=vibey-gh",
                "-F",
                "version=0.0.0.dev0",
                "--user",
                "__token__:bogus",
                url,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.stdout.strip()

    assert status("file_upload") == "403", "a recognised action should reach authentication"
    assert status("yank") == "405", "if this is no longer 405, PyPI may have shipped a yank API"


def test_governance_paths_match_the_founding_documents_by_default():
    patterns = YankConfig().governance_paths
    for path in (
        "docs/constitution.md",
        "docs/commandments.md",
        "docs/bill-of-rights.md",
        "docs/sd-01-counterparties-trust-verification.md",
    ):
        assert SupersededReport.governance_changed(patterns, [path]), path
    assert not SupersededReport.governance_changed(patterns, ["docs/architecture.md", "README.md"])
    assert not SupersededReport.governance_changed(patterns, [])


def test_a_ratified_governance_change_supersedes_everything(monkeypatch):
    """Article V.4: retention window and per-index switches are both overridden.

    The config below disables reporting on both indexes and keeps two rollback
    targets — and none of that survives a ratified change to the constitution: the
    rule is law, the config is machinery, and no artifact circulates under
    superseded law."""
    _index(
        monkeypatch,
        {
            "releases": {
                "1.0.0": [{}],
                "1.1.0": [{}],
                "1.2.0": [{}],
                "1.3.0": [{}],
            }
        },
    )
    cfg = _cfg(pypi=False, testpypi=False, keep=2)
    report = SupersededReport.report_superseded(
        cfg, SupersededReport.PYPI, "pkg", "1.3.0", changed_files=["docs/constitution.md"]
    )
    assert report.governance is True
    assert report.superseded == ("1.2.0", "1.1.0", "1.0.0")


def test_an_ordinary_release_never_claims_governance(monkeypatch):
    _index(monkeypatch, {"releases": {"1.0.0": [{}], "1.1.0": [{}]}})
    cfg = _cfg(pypi=True, keep=0)
    report = SupersededReport.report_superseded(
        cfg, SupersededReport.PYPI, "pkg", "1.1.0", changed_files=["vibey_gh/cli.py", "README.md"]
    )
    assert report.governance is False
    assert report.superseded == ("1.0.0",)


def test_governance_paths_load_from_toml(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[yank]\ngovernance_paths = ["LAW.md"]\n', encoding="utf-8"
    )
    cfg = InfrastructureGhConfig.load_config(tmp_path)
    assert cfg.yank.governance_paths == ("LAW.md",)
    assert SupersededReport.governance_changed(cfg.yank.governance_paths, ["LAW.md"])
    assert not SupersededReport.governance_changed(
        cfg.yank.governance_paths, ["docs/constitution.md"]
    )


# --- the Article V.4 checklist (#702) ----------------------------------------------------

_MANAGE = "https://pypi.org/manage/project/p/releases/"


def _superseded(index="pypi", governance=True):
    return SupersededReport(
        index, superseded=("2.1.0", "2.0.0"), manage_url=_MANAGE, governance=governance
    )


def test_checklist_names_article_v4_for_governance():
    assert _superseded().checklist_markdown("2.2.0") == (
        "## Releases superseded by 2.2.0 on PyPI\n"
        "\n"
        "**Article V.4 — a ratified governance change.** Every previous release is named,"
        " zero exceptions, no retention window. This is the maintainer's immediate next act.\n"
        "\n"
        "PyPI offers no yank API (see vibey_gh/yank.py), so each release is yanked by hand at"
        f" {_MANAGE} — Options, Yank.\n"
        "\n"
        "- [ ] 2.1.0\n"
        "- [ ] 2.0.0\n"
    )
    heading = _superseded("testpypi").checklist_markdown("2.2.0").splitlines()[0]
    assert heading == "## Releases superseded by 2.2.0 on TestPyPI"


def test_checklist_for_housekeeping():
    text = _superseded(governance=False).checklist_markdown("2.2.0")
    assert "Retention housekeeping: releases older than the configured keep window." in text
    assert "Article V.4" not in text


def test_an_empty_report_has_no_checklist():
    assert SupersededReport("pypi").checklist_markdown("1.0.0") == ""


def _args(out):
    return argparse.Namespace(
        index="pypi", project="p", version="2.2.0", governance_since="", checklist_out=str(out)
    )


@pytest.mark.parametrize(("superseded", "written"), [(("2.0.0",), True), ((), False)])
def test_cli_writes_the_checklist_only_when_there_is_one(tmp_path, capsys, superseded, written):
    report = SupersededReport("pypi", superseded=superseded, manage_url=_MANAGE)
    out = tmp_path / "yank.md"
    assert Cli._report_superseded(_args(out), reporter=lambda *a, **k: report) == 0
    printed = capsys.readouterr().out
    assert out.is_file() is written
    assert (f"vibey-gh: wrote the yank checklist to {out}" in printed) is written
    if written:
        assert out.read_text(encoding="utf-8") == report.checklist_markdown("2.2.0")


def test_cli_reports_an_unwritable_checklist_without_failing_the_release(tmp_path, capsys):
    report = _superseded()
    assert Cli._report_superseded(_args(tmp_path), reporter=lambda *a, **k: report) == 0
    assert "could not write the yank checklist" in capsys.readouterr().err


def test_the_parser_accepts_checklist_out(tmp_path, capsys):
    """A directory with no config leaves yanking off, so nothing is read and nothing written."""
    out = tmp_path / "yank.md"
    argv = ["report-superseded", "--index", "pypi", "--project", "p", "--version", "2.2.0"]
    with contextlib.chdir(tmp_path):
        assert Cli.main([*argv, "--checklist-out", str(out)]) == 0
    assert not out.exists()
