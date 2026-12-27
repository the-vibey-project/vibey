# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The prompt and review stores and the latest-revision read (plan sections 14.3-14.5)."""

import os
from pathlib import Path

import pytest

from tests.infrastructure.media.test_stores_spend_catalog import PROJECT, _Projects, _record
from vibey.domain.engine.models.asset_decision import AssetDecision
from vibey.domain.engine.models.media_decision_record import MediaDecisionRecord
from vibey.infrastructure.engine.models.untrusted_path_error import UntrustedPathError
from vibey.infrastructure.engine.repositories.file_media_asset_store import FileMediaAssetStore
from vibey.infrastructure.engine.repositories.file_media_prompt_store import FileMediaPromptStore
from vibey.infrastructure.engine.repositories.file_media_review_store import FileMediaReviewStore


async def test_latest_is_the_highest_revision_and_none_before_any(tmp_path: Path) -> None:
    store = FileMediaAssetStore(_Projects(tmp_path))
    assert await store.latest(PROJECT, 1, "home.hero") is None
    for revision in (1, 2, 10):
        await store.save(PROJECT, 1, _record(revision=revision))
    latest = await store.latest(PROJECT, 1, "home.hero")
    assert latest is not None and latest.revision == 10
    folder = tmp_path / ".vibey/runs/1/visual/media/home.hero"
    (folder / "notes.txt").write_text("ignored")
    (folder / "x.json").write_text("{}")
    again = await store.latest(PROJECT, 1, "home.hero")
    assert again is not None and again.revision == 10


async def test_latest_with_an_empty_asset_folder_is_none(tmp_path: Path) -> None:
    (tmp_path / ".vibey/runs/1/visual/media/home.hero").mkdir(parents=True)
    assert await FileMediaAssetStore(_Projects(tmp_path)).latest(PROJECT, 1, "home.hero") is None


async def test_latest_for_an_asset_with_no_folder_yet_is_none(tmp_path: Path) -> None:
    (tmp_path / ".vibey/runs/1/visual/media").mkdir(parents=True)
    assert await FileMediaAssetStore(_Projects(tmp_path)).latest(PROJECT, 1, "home.hero") is None


async def test_latest_refuses_a_link_where_the_folder_belongs(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    base = tmp_path / "repo/.vibey/runs/1/visual/media"
    base.mkdir(parents=True)
    os.symlink(outside, base / "home.hero")
    with pytest.raises(UntrustedPathError):
        await FileMediaAssetStore(_Projects(tmp_path / "repo")).latest(PROJECT, 1, "home.hero")


async def test_latest_refuses_a_file_where_the_folder_belongs(tmp_path: Path) -> None:
    base = tmp_path / ".vibey/runs/1/visual/media"
    base.mkdir(parents=True)
    (base / "home.hero").write_text("not a directory")
    with pytest.raises(UntrustedPathError):
        await FileMediaAssetStore(_Projects(tmp_path)).latest(PROJECT, 1, "home.hero")


async def test_a_prompt_is_recorded_per_revision_and_published_with_the_history(
    tmp_path: Path,
) -> None:
    store = FileMediaPromptStore(_Projects(tmp_path))
    assert await store.load(PROJECT, 1, "home.hero", 1) is None
    first = await store.save(PROJECT, 1, "home.hero", 1, "a red door")
    assert first == ".vibey/context/visual/prompts/home.hero.md"
    await store.save(PROJECT, 1, "home.hero", 2, "a redder door")
    assert await store.load(PROJECT, 1, "home.hero", 2) == "a redder door"
    published = (tmp_path / first).read_text()
    assert published.index("a red door") < published.index("a redder door")
    await store.save(PROJECT, 1, "home.hero", 2, "a redder door")  # replay: same bytes
    assert (tmp_path / first).read_text() == published


async def test_a_different_prompt_for_a_recorded_revision_is_refused(tmp_path: Path) -> None:
    store = FileMediaPromptStore(_Projects(tmp_path))
    await store.save(PROJECT, 1, "home.hero", 1, "a red door")
    with pytest.raises(ValueError, match="different prompt"):
        await store.save(PROJECT, 1, "home.hero", 1, "a blue door")


async def test_a_gap_in_the_revisions_is_skipped_in_the_published_history(tmp_path: Path) -> None:
    store = FileMediaPromptStore(_Projects(tmp_path))
    path = await store.save(PROJECT, 1, "home.hero", 3, "third")
    text = (tmp_path / path).read_text()
    assert "Revision 3" in text and "Revision 1" not in text


async def test_a_decision_is_immutable_and_a_replay_is_a_noop(tmp_path: Path) -> None:
    store = FileMediaReviewStore(_Projects(tmp_path))
    assert await store.load_decision(PROJECT, 1, "home.hero", 1) is None
    decision = MediaDecisionRecord("home.hero", 1, AssetDecision.REGENERATE, "redder")
    assert await store.save_decision(PROJECT, 1, decision) is True
    assert await store.load_decision(PROJECT, 1, "home.hero", 1) == decision
    assert await store.save_decision(PROJECT, 1, decision) is False
    with pytest.raises(ValueError, match="already has a decision"):
        await store.save_decision(
            PROJECT, 1, MediaDecisionRecord("home.hero", 1, AssetDecision.ACCEPTED)
        )
    assert (tmp_path / ".vibey/runs/1/visual/review/home.hero/1.json").is_file()


async def test_previews_and_the_review_are_published_under_context(tmp_path: Path) -> None:
    store = FileMediaReviewStore(_Projects(tmp_path))
    preview = await store.write_preview(PROJECT, 1, "index", "# gallery")
    assert preview == ".vibey/context/visual/previews/index.md"
    review = await store.write_review(PROJECT, 1, "# review")
    assert (tmp_path / preview).read_text() == "# gallery"
    assert (tmp_path / review).read_text() == "# review"
    with pytest.raises(ValueError):
        await store.write_preview(PROJECT, 1, "../escape", "x")


async def test_the_new_stores_refuse_an_unknown_project(tmp_path: Path) -> None:
    unknown = _Projects(tmp_path, known=False)
    for call in (
        FileMediaPromptStore(unknown).load(PROJECT, 1, "a", 1),
        FileMediaReviewStore(unknown).load_decision(PROJECT, 1, "a", 1),
    ):
        with pytest.raises(LookupError):
            await call
