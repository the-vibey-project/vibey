# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Real-git integration tests for IntegrationBranch -- no mocking, same
rule as the rest of infrastructure/git/'s tests."""

from pathlib import Path
from uuid import UUID

import pytest

from vibey.domain.engine.models.foreign_branch_refused import ForeignBranchRefused
from vibey.domain.engine.services.worktree_naming import WorktreeNaming
from vibey.infrastructure.engine.models.worktree_error import WorktreeError
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.git_worktree_manager import GitWorktreeManager
from vibey.infrastructure.engine.services.integration_branch import IntegrationBranch
from vibey.infrastructure.engine.services.interfaces.integration_branch_interface import (
    IntegrationBranchInterface,
)

PROJECT = UUID("893c4fc1-542e-411e-a10a-3aef784b1540")
OTHER = UUID("11111111-2222-3333-4444-555555555555")


def _naming(cycle: int = 1, project: UUID = PROJECT) -> WorktreeNaming:
    return WorktreeNaming(project, cycle)


async def _run(*argv: str) -> None:
    result = await CleanGitEnvSubprocessExecutor().execute(argv)
    assert result.returncode == 0, result.stderr


@pytest.fixture
async def repo(tmp_path: Path) -> Path:
    await _run("git", "-C", str(tmp_path), "init", "-q", "-b", "main")
    await _run("git", "-C", str(tmp_path), "config", "user.email", "test@example.com")
    await _run("git", "-C", str(tmp_path), "config", "user.name", "Test")
    (tmp_path / "README.md").write_text("hello\n")
    await _run("git", "-C", str(tmp_path), "add", "README.md")
    await _run("git", "-C", str(tmp_path), "commit", "-q", "-m", "initial")
    return tmp_path


async def _make_item_branch(
    repo: Path, cycle: int, item_id: str, filename: str, *, project: UUID = PROJECT
) -> None:
    worktrees = GitWorktreeManager(repo, naming=_naming(cycle, project))
    path = await worktrees.create(item_id)
    (path / filename).write_text(f"content from {item_id}\n")
    await _run("git", "-C", str(path), "add", filename)
    await _run("git", "-C", str(path), "commit", "-q", "-m", f"add {filename}")


async def test_merge_item_accumulates_multiple_non_conflicting_items(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "a.txt")
    await _make_item_branch(repo, 1, "item-2", "b.txt")
    integration = IntegrationBranch(repo, naming=_naming())

    first = await integration.merge_item("item-1")
    second = await integration.merge_item("item-2")

    assert first.ok
    assert second.ok
    path = await integration.ensure()
    assert (path / "a.txt").exists()
    assert (path / "b.txt").exists()
    assert isinstance(integration, IntegrationBranchInterface)


async def test_merge_item_detects_a_real_conflict_and_leaves_a_clean_worktree(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "shared.txt")
    # item-2 branches from the same original HEAD and edits the same new
    # path differently -- a genuine conflict, not simulated.
    worktrees = GitWorktreeManager(repo, naming=_naming())
    item_2_path = await worktrees.create("item-2")
    (item_2_path / "shared.txt").write_text("conflicting content from item-2\n")
    await _run("git", "-C", str(item_2_path), "add", "shared.txt")
    await _run("git", "-C", str(item_2_path), "commit", "-q", "-m", "add shared.txt differently")

    integration = IntegrationBranch(repo, naming=_naming())
    first = await integration.merge_item("item-1")
    second = await integration.merge_item("item-2")

    assert first.ok
    assert not second.ok
    assert second.detail

    # the worktree is left clean -- no merge in progress -- so the next
    # merge_item() call (a repair, or the next item) isn't blocked by it.
    path = await integration.ensure()
    status = await CleanGitEnvSubprocessExecutor().execute(
        ("git", "-C", str(path), "status", "--porcelain=v1")
    )
    assert "UU" not in status.stdout
    merge_head = path / ".git"
    assert merge_head.exists()  # sanity: still a real worktree
    in_progress = await CleanGitEnvSubprocessExecutor().execute(
        ("git", "-C", str(path), "rev-parse", "--verify", "-q", "MERGE_HEAD")
    )
    assert in_progress.returncode != 0  # no merge in progress


async def test_ensure_does_not_wipe_prior_merges(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "a.txt")
    integration = IntegrationBranch(repo, naming=_naming())
    await integration.merge_item("item-1")

    path = await integration.ensure()

    assert (path / "a.txt").exists()


async def test_integration_branch_name_matches_the_domain_scheme(repo: Path) -> None:
    naming = _naming(cycle=3)
    integration = IntegrationBranch(repo, naming=naming)
    path = await integration.ensure()

    branches = await CleanGitEnvSubprocessExecutor().execute(
        ("git", "-C", str(repo), "branch", "--list", naming.integration_branch)
    )
    assert "vibey/893c4fc1/3/integration" in branches.stdout
    assert path == repo / ".vibey" / "worktrees" / "893c4fc1" / "3" / "integration"


async def test_another_projects_item_branch_is_never_merged(repo: Path) -> None:
    """Two projects in one repository, cycle 1 each: an item branch under this project's
    name that another project created is refused before the merge -- and before this
    project's integration worktree is even created."""
    await _make_item_branch(repo, 1, "item-1", "theirs.txt", project=OTHER)
    await GitWorktreeManager(repo, naming=_naming(1, OTHER)).remove("item-1")
    # Their branch, renamed to our name: `git branch -m` carries their ownership record.
    theirs = _naming(1, OTHER).branch("item-1")
    await _run("git", "-C", str(repo), "branch", "-m", theirs, _naming().branch("item-1"))
    integration = IntegrationBranch(repo, naming=_naming())

    with pytest.raises(ForeignBranchRefused, match=f"records project {OTHER}"):
        await integration.merge_item("item-1")

    assert not (repo / _naming().worktree_subpath("integration")).exists()


async def _merge_messages(repo: Path, trailer: str | None) -> str:
    if trailer is not None:
        (repo / ".vibey-gh.toml").write_text(f'[fingerprint]\ntrailer = "{trailer}"\n')
        await _run("git", "-C", str(repo), "add", ".vibey-gh.toml")
        await _run("git", "-C", str(repo), "commit", "-q", "-m", "declare provenance")
    await _make_item_branch(repo, 1, "item-1", "a.txt")
    await _make_item_branch(repo, 1, "item-2", "b.txt")
    integration = IntegrationBranch(repo, naming=_naming())
    assert (await integration.merge_item("item-1")).ok
    assert (await integration.merge_item("item-2")).ok
    log = await CleanGitEnvSubprocessExecutor().execute(
        ("git", "-C", str(await integration.ensure()), "log", "--merges", "--format=%B")
    )
    return log.stdout


async def test_a_merge_commit_carries_the_trailer_the_repository_declares(repo: Path) -> None:
    """Repository hooks do not run for vibey's merges, so the trailer is vibey's to add."""
    message = await _merge_messages(repo, "Made-With: vibey")

    assert message.startswith("Merge branch 'vibey/")
    assert message.rstrip().endswith("\n\nMade-With: vibey")


async def test_a_repository_that_declares_no_trailer_keeps_gits_own_message(repo: Path) -> None:
    message = await _merge_messages(repo, None)

    assert message.startswith("Merge branch 'vibey/")
    assert "Made-With" not in message


async def _head(path: Path) -> str:
    result = await CleanGitEnvSubprocessExecutor().execute(
        ("git", "-C", str(path), "rev-parse", "HEAD")
    )
    return result.stdout.strip()


async def test_a_merge_can_be_undone_even_when_it_could_have_fast_forwarded(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "a.txt")
    integration = IntegrationBranch(repo, naming=_naming())
    path = await integration.ensure()
    before = await _head(path)
    await integration.merge_item("item-1")
    await integration.merge_item("item-1")  # a replayed job: already up to date

    assert await integration.undo_merge("item-1")

    assert await _head(path) == before
    assert not (path / "a.txt").exists()
    assert not await integration.undo_merge("item-1")  # nothing of item-1's left


async def test_only_the_top_merge_of_that_item_is_ever_undone(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "a.txt")
    await _make_item_branch(repo, 1, "item-2", "b.txt")
    integration = IntegrationBranch(repo, naming=_naming())
    await integration.merge_item("item-1")
    await integration.merge_item("item-2")

    assert not await integration.undo_merge("item-1")

    assert (await integration.ensure() / "a.txt").exists()


async def test_what_reconciling_changed_joins_the_items_merge(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "a.txt")
    integration = IntegrationBranch(repo, naming=_naming())
    path = await integration.ensure()
    base = await _head(path)
    await integration.merge_item("item-1")
    (path / "left-by-setup.txt").write_text("not reconciling's\n")
    before = await integration.changes()
    (path / "joined.txt").write_text("joined\n")
    (path / "a.txt").write_text("rewritten\n")

    await integration.absorb("item-1", before)

    assert await integration.changes() == before
    assert await integration.undo_merge("item-1")
    assert await _head(path) == base
    assert not (path / "joined.txt").exists()


async def test_absorbing_commits_separately_when_the_merge_is_not_on_top(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "a.txt")
    await _make_item_branch(repo, 1, "item-2", "b.txt")
    integration = IntegrationBranch(repo, naming=_naming())
    await integration.merge_item("item-1")
    await integration.merge_item("item-2")
    path = await integration.ensure()
    top = await _head(path)
    await integration.absorb("item-1", await integration.changes())
    assert await _head(path) == top  # nothing changed, nothing committed
    (path / "joined.txt").write_text("joined\n")

    await integration.absorb("item-1", frozenset())

    assert await _head(path) != top
    assert await integration.changes() == frozenset()


async def test_a_git_command_that_fails_while_reconciling_is_raised(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "a.txt")
    integration = IntegrationBranch(repo, naming=_naming())
    await integration.merge_item("item-1")
    (await integration.ensure() / "joined.txt").write_text("joined\n")

    with pytest.raises(WorktreeError):
        await integration.absorb("item-9", frozenset())


async def _conflicting(repo: Path, files: dict[str, tuple[str | None, str | None]]) -> None:
    """Two item branches that disagree about each file; None deletes it."""
    for name in files:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("base\n")
    await _run("git", "-C", str(repo), "add", "-A")
    await _run("git", "-C", str(repo), "commit", "-q", "-m", "shared files")
    worktrees = GitWorktreeManager(repo, naming=_naming())
    for side, item in enumerate(("item-1", "item-2")):
        path = await worktrees.create(item)
        for name, contents in files.items():
            text = contents[side]
            if text is None:
                (path / name).unlink()
            else:
                (path / name).write_text(text)
        await _run("git", "-C", str(path), "add", "-A")
        await _run("git", "-C", str(path), "commit", "-q", "-m", item)


async def test_a_conflict_only_in_generated_files_is_merged_for_regeneration(repo: Path) -> None:
    await _conflicting(
        repo,
        {
            "api/openapi.json": ("one\n", "two\n"),
            "app/generated.ts": ("one\n", None),
            "app/other.ts": (None, "two\n"),
        },
    )
    integration = IntegrationBranch(repo, naming=_naming(), generated=("api/*.json", "app/*.ts"))
    await integration.merge_item("item-1")

    outcome = await integration.merge_item("item-2")

    assert outcome.ok, outcome.detail
    path = await integration.ensure()
    assert (path / "api" / "openapi.json").read_text() == "two\n"
    assert not (path / "app" / "generated.ts").exists()
    assert (path / "app" / "other.ts").read_text() == "two\n"
    assert await integration.changes() == frozenset()
    assert await integration.undo_merge("item-2")


async def test_a_conflict_that_reaches_a_written_file_is_still_a_conflict(repo: Path) -> None:
    await _conflicting(repo, {"api.json": ("one\n", "two\n"), "src.py": ("one\n", "two\n")})
    integration = IntegrationBranch(repo, naming=_naming(), generated=("*.json",))
    await integration.merge_item("item-1")

    outcome = await integration.merge_item("item-2")

    assert not outcome.ok
    assert await integration.changes() == frozenset()


async def test_a_merge_that_fails_without_conflicting_paths_stays_failed(repo: Path) -> None:
    await _make_item_branch(repo, 1, "item-1", "a.json")
    integration = IntegrationBranch(repo, naming=_naming(), generated=("*.json",))
    path = await integration.ensure()
    (path / "a.json").write_text("in the way\n")

    assert not (await integration.merge_item("item-1")).ok
