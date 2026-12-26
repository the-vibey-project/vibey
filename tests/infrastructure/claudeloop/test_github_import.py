# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for infrastructure/github_import.py — parsing and import helpers."""

from __future__ import annotations

import json
from pathlib import Path
from subprocess import CalledProcessError
from urllib.error import HTTPError, URLError

import pytest

from tests.fakes.claudeloop_doctor import ScriptedHostCommands
from tests.fakes.recording_opener import RecordingOpener
from vibey.infrastructure.claudeloop.services.imported_issue import ImportedIssue


class TestParseIssueRef:
    def test_valid_ref(self) -> None:
        owner, repo, num = ImportedIssue.parse_issue_ref("owner/repo#42")
        assert owner == "owner"
        assert repo == "repo"
        assert num == 42

    def test_whitespace_stripped(self) -> None:
        owner, repo, num = ImportedIssue.parse_issue_ref("  owner/repo#1  ")
        assert owner == "owner"
        assert num == 1

    def test_no_hash_raises(self) -> None:
        with pytest.raises(ValueError, match="OWNER/REPO#N"):
            ImportedIssue.parse_issue_ref("owner/repo")

    def test_no_slash_raises(self) -> None:
        with pytest.raises(ValueError, match="OWNER/REPO#N"):
            ImportedIssue.parse_issue_ref("repo#42")

    def test_empty_owner_raises(self) -> None:
        with pytest.raises(ValueError, match="OWNER/REPO#N"):
            ImportedIssue.parse_issue_ref("/repo#42")

    def test_empty_repo_raises(self) -> None:
        with pytest.raises(ValueError, match="OWNER/REPO#N"):
            ImportedIssue.parse_issue_ref("owner/#42")

    def test_non_numeric_issue_raises(self) -> None:
        with pytest.raises(ValueError, match="OWNER/REPO#N"):
            ImportedIssue.parse_issue_ref("owner/repo#abc")


class TestParseRepoRef:
    def test_simple_repo(self) -> None:
        owner, repo, ref = ImportedIssue.parse_repo_ref("owner/repo")
        assert owner == "owner"
        assert repo == "repo"
        assert ref is None

    def test_repo_with_ref(self) -> None:
        owner, repo, ref = ImportedIssue.parse_repo_ref("owner/repo@main")
        assert owner == "owner"
        assert repo == "repo"
        assert ref == "main"

    def test_whitespace_stripped(self) -> None:
        owner, repo, ref = ImportedIssue.parse_repo_ref("  owner/repo@v1  ")
        assert owner == "owner"
        assert ref == "v1"

    def test_no_slash_raises(self) -> None:
        with pytest.raises(ValueError, match="OWNER/REPO"):
            ImportedIssue.parse_repo_ref("noslash")

    def test_empty_owner_raises(self) -> None:
        with pytest.raises(ValueError, match="OWNER/REPO"):
            ImportedIssue.parse_repo_ref("/repo")

    def test_empty_repo_raises(self) -> None:
        with pytest.raises(ValueError, match="OWNER/REPO"):
            ImportedIssue.parse_repo_ref("owner/")

    def test_empty_ref_treated_as_none(self) -> None:
        owner, repo, ref = ImportedIssue.parse_repo_ref("owner/repo@")
        assert ref is None


class TestImportedIssue:
    def test_as_prompt_fragment(self) -> None:
        issue = ImportedIssue(
            owner="o",
            repo="r",
            number=1,
            title="Fix bug",
            body="The fix",
            url="https://example.com",
        )
        fragment = issue.as_prompt_fragment()
        assert "o/r#1" in fragment
        assert "Fix bug" in fragment
        assert "The fix" in fragment
        assert fragment.endswith("Source: https://example.com")


class TestMaterializeIssueAttachment:
    def test_writes_markdown(self, tmp_path: Path) -> None:
        issue = ImportedIssue(
            owner="owner",
            repo="repo",
            number=42,
            title="Title",
            body="Body text",
            url="https://github.com/owner/repo/issues/42",
        )
        result = ImportedIssue.materialize_issue_attachment(issue, tmp_path / "attachments")
        assert result.is_file()
        content = result.read_text(encoding="utf-8")
        assert "# Title" in content
        assert "Body text" in content
        assert "https://github.com/owner/repo/issues/42" in content

    def test_creates_directory(self, tmp_path: Path) -> None:
        issue = ImportedIssue(
            owner="o",
            repo="r",
            number=1,
            title="T",
            body="B",
            url="u",
        )
        attachments = tmp_path / "deep" / "attachments"
        ImportedIssue.materialize_issue_attachment(issue, attachments)
        assert attachments.is_dir()


class TestImportGithubIssue:
    def test_import_via_gh_cli(self) -> None:
        host = ScriptedHostCommands(
            '{"title":"Test","body":"Body","html_url":"https://github.com/o/r/issues/1"}'
        )

        issue = ImportedIssue.import_github_issue("o/r#1", run=host.run)

        assert (issue.owner, issue.repo, issue.number) == ("o", "r", 1)
        assert (issue.title, issue.body) == ("Test", "Body")
        assert host.runs == [["gh", "api", "repos/o/r/issues/1"]]

    @pytest.mark.parametrize(
        "failure",
        [FileNotFoundError("gh not found"), CalledProcessError(1, ["gh"], stderr="error")],
        ids=["gh-missing", "gh-error"],
    )
    def test_import_falls_back_to_the_api(self, failure: Exception) -> None:
        asked: list[tuple[str, str, int]] = []

        def fetch_issue(owner: str, repo: str, number: int) -> dict[str, object]:
            asked.append((owner, repo, number))
            return {"title": "API Title", "body": "API Body", "html_url": "u"}

        issue = ImportedIssue.import_github_issue(
            "owner/repo#42", run=ScriptedHostCommands(failure=failure).run, fetch_issue=fetch_issue
        )

        assert (issue.title, issue.body) == ("API Title", "API Body")
        assert asked == [("owner", "repo", 42)]


class TestFetchIssueApi:
    @pytest.mark.parametrize(
        ("environment", "authorization"),
        [
            ({}, None),
            ({"GITHUB_TOKEN": "ghp_abc123"}, "Bearer ghp_abc123"),
            ({"GH_TOKEN": "gh_token_xyz"}, "Bearer gh_token_xyz"),
        ],
        ids=["no-token", "github-token", "gh-token"],
    )
    def test_success(
        self,
        monkeypatch: pytest.MonkeyPatch,
        environment: dict[str, str],
        authorization: str | None,
    ) -> None:
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        monkeypatch.delenv("GH_TOKEN", raising=False)
        for name, value in environment.items():
            monkeypatch.setenv(name, value)
        opener = RecordingOpener(json.dumps({"title": "T"}).encode("utf-8"))

        data = ImportedIssue._fetch_issue_api("o", "r", 1, opener=opener)

        assert data["title"] == "T"
        assert opener.requests[0].full_url == "https://api.github.com/repos/o/r/issues/1"
        assert opener.requests[0].headers.get("Authorization") == authorization

    @pytest.mark.parametrize(
        "outcome",
        [
            HTTPError("url", 404, "Not Found", {}, None),  # type: ignore[arg-type]
            URLError("connection refused"),
            TimeoutError("timed out"),
            b"not json",
        ],
        ids=["http", "url", "timeout", "not-json"],
    )
    def test_failure_raises_runtime_error(self, outcome: bytes | Exception) -> None:
        with pytest.raises(RuntimeError, match="failed to import o/r#1"):
            ImportedIssue._fetch_issue_api("o", "r", 1, opener=RecordingOpener(outcome))
