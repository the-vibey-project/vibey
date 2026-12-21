# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Immutable version tags and idempotent releases through the forge adapter."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.infrastructure.gh.forge_doubles import RecordingForge
from vibey.infrastructure.gh.models.forge_release import ForgeRelease
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.models.github_release_config import GithubReleaseConfig
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.release_result import ReleaseResult


def cfg(tmp_path: Path, **release) -> GhConfig:
    (tmp_path / "pyproject.toml").write_text('[project]\nname="x"\nversion="1.2.3"\n')
    return GhConfig(
        root=tmp_path,
        version_files=("pyproject.toml",),
        github_release=GithubReleaseConfig(**release),
    )


def test_config_parses_and_validates(tmp_path):
    (tmp_path / ".vibey-gh.toml").write_text(
        '[github_release]\nenabled=false\ntag_prefix="release-"\ngenerate_notes=false\n'
        "require_new_version=true\n"
    )
    value = InfrastructureGhConfig.load_config(tmp_path).github_release
    assert value == GithubReleaseConfig(False, "release-", False, True)
    for prefix in ("", "bad tag"):
        with pytest.raises(ValueError, match="tag_prefix"):
            GithubReleaseConfig(tag_prefix=prefix)


def test_existing_matching_tag_and_release_are_idempotent(tmp_path):
    forge = RecordingForge(
        tag_target=("abc", ""),
        release_by_tag=(ForgeRelease(tag="v1.2.3"), ""),
    )
    result = ReleaseResult.publish(cfg(tmp_path), target="abc", forge=forge)
    assert result == ReleaseResult("v1.2.3", "abc", False, False)
    assert ("for_repository", "o/r") in forge.calls
    assert not any(call[0].startswith("create") for call in forge.calls)


def test_creates_tag_and_generated_release(tmp_path):
    forge = RecordingForge(
        tag_target=(None, ""),
        create_tag=(True, ""),
        release_by_tag=(None, ""),
        create_release=(ForgeRelease(tag="v2.0.0", name="v2.0.0"), ""),
    )
    result = ReleaseResult.publish(cfg(tmp_path), target="def", version="2.0.0", forge=forge)
    assert result.tag_created and result.release_created
    assert ("create_tag", "v2.0.0", "def") in forge.calls
    made = (
        "create_release",
        "v2.0.0",
        ("generate_notes", True),
        ("target", "def"),
        ("title", "v2.0.0"),
    )
    assert made in forge.calls


def test_release_without_generated_notes(tmp_path):
    forge = RecordingForge(
        tag_target=("abc", ""),
        release_by_tag=(None, ""),
        create_release=(ForgeRelease(tag="release-1.2.3"), ""),
    )
    config = cfg(tmp_path, tag_prefix="release-", generate_notes=False)
    ReleaseResult.publish(config, target="abc", forge=forge)
    made = [call for call in forge.calls if call[0] == "create_release"]
    expected = [
        (
            "create_release",
            "release-1.2.3",
            ("generate_notes", False),
            ("target", "abc"),
            ("title", "release-1.2.3"),
        )
    ]
    assert made == expected


@pytest.mark.parametrize(
    "answers,match",
    [
        (
            {"repository_name": ("", "gh repo view --json nameWithOwner: no repo")},
            "could not identify the repository: gh repo view",
        ),
        (
            {"tag_target": (None, ""), "create_tag": (False, "denied")},
            "could not create immutable tag v1.2.3: denied",
        ),
        (
            {
                "tag_target": ("abc", ""),
                "release_by_tag": (None, ""),
                "create_release": (None, "denied"),
            },
            "tag v1.2.3 exists but release creation failed: denied",
        ),
    ],
)
def test_release_failures_are_safe(tmp_path, answers, match):
    with pytest.raises(RuntimeError, match=match):
        ReleaseResult.publish(cfg(tmp_path), target="abc", forge=RecordingForge(**answers))


def test_existing_tag_at_other_sha_is_a_no_op_by_default(tmp_path):
    forge = RecordingForge(tag_target=("other", ""))
    result = ReleaseResult.publish(cfg(tmp_path), target="abc", forge=forge)
    assert result == ReleaseResult("v1.2.3", "other", False, False)
    # never reaches the release-view/create step
    assert not any(call[0] in {"release_by_tag", "create_release"} for call in forge.calls)


def test_existing_tag_at_other_sha_raises_when_new_version_required(tmp_path):
    forge = RecordingForge(tag_target=("other", ""))
    config = cfg(tmp_path, require_new_version=True)
    with pytest.raises(RuntimeError, match="refusing to move"):
        ReleaseResult.publish(config, target="abc", forge=forge)


def test_disabled_release_does_not_touch_github(tmp_path):
    forge = RecordingForge()
    with pytest.raises(RuntimeError) as raised:
        ReleaseResult.publish(cfg(tmp_path, enabled=False), target="abc", forge=forge)
    assert str(raised.value) == "releases are disabled by [github_release]"
    assert forge.calls == []


def test_a_tag_the_forge_could_not_read_is_created_and_the_create_says_why(tmp_path):
    forge = RecordingForge(
        tag_target=(None, "gh api repos/o/r/git/ref/tags/v1.2.3: HTTP 502"),
        create_tag=(False, "Reference already exists"),
    )
    with pytest.raises(RuntimeError) as raised:
        ReleaseResult.publish(cfg(tmp_path), target="abc", forge=forge)
    expected = "could not create immutable tag v1.2.3: Reference already exists"
    assert str(raised.value) == expected


def test_publication_on_github_is_todays_argv(monkeypatch, tmp_path, fake_gh):
    monkeypatch.delenv("GH_REPO", raising=False)
    view = "repo view --json nameWithOwner"
    ref = "api repos/o/r/git/ref/tags/v1.0.0"
    tag = "api repos/o/r/git/refs --method POST --field ref=refs/tags/v1.0.0 --field sha=abc"
    shown = "release view v1.0.0 --repo o/r"
    made = "release create v1.0.0 --repo o/r --target abc --title v1.0.0 --generate-notes"
    fake_gh.script(
        {
            view: {"out": '{"nameWithOwner":"o/r"}'},
            ref: {"err": "gh: Not Found (HTTP 404)\n", "code": 1},
            tag: {"out": "{}"},
            shown: {"err": "release not found\n", "code": 1},
            made: {"out": "https://github.com/o/r/releases/tag/v1.0.0\n"},
        }
    )
    forge = GitHubForge(root=tmp_path)
    result = ReleaseResult.publish(cfg(tmp_path), target="abc", version="1.0.0", forge=forge)
    assert result == ReleaseResult("v1.0.0", "abc", True, True)
    cwd = str(tmp_path.resolve())
    expected = [
        {"argv": line.split(), "cwd": cwd, "stdin": None} for line in (view, ref, tag, shown, made)
    ]
    assert fake_gh.invocations() == expected
