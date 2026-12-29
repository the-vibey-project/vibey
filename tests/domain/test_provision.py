# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import pytest

from vibey.domain.engine.models.provision_spec import ProvisionSpec
from vibey.domain.engine.models.router_file import RouterFile
from vibey.domain.engine.services.provision import Provision


def spec() -> ProvisionSpec:
    return ProvisionSpec(
        non_negotiables=("no secrets in the repo", "tests before code"),
        plugins=("software-architecture", "quality-engineering"),
    )


def test_router_file_names_match_adr_0011() -> None:
    assert {member.value for member in RouterFile} == {
        "CLAUDE.md",
        "AGENTS.md",
        "CURSOR.md",
        "GEMINI.md",
        "QWEN.md",
    }


def test_render_block_contains_markers_and_content() -> None:
    block = Provision.render_block(spec())
    assert block.startswith(Provision.BEGIN_MARKER)
    assert block.rstrip().endswith(Provision.END_MARKER)
    assert "no secrets in the repo" in block
    assert "software-architecture" in block


def test_render_block_handles_empty_non_negotiables_and_plugins() -> None:
    block = Provision.render_block(ProvisionSpec((), ()))
    assert "- None" in block
    assert "none" in block


def test_merge_router_with_no_existing_content_returns_the_block_verbatim() -> None:
    block = Provision.render_block(spec())
    assert Provision.merge_router(None, block) == block
    assert Provision.merge_router("", block) == block


def test_merge_router_appends_block_to_unmarked_hand_written_content() -> None:
    block = Provision.render_block(spec())
    existing = "# My project\n\nSome hand-written notes.\n"
    merged = Provision.merge_router(existing, block)
    assert merged.startswith(existing)
    assert block in merged


def test_merge_router_replaces_only_the_vibey_span_and_preserves_the_rest() -> None:
    old_block = Provision.render_block(ProvisionSpec(("old rule",), ()))
    existing = f"# Hand-written header\n\n{old_block}\n# Hand-written footer\n"
    new_block = Provision.render_block(spec())

    merged = Provision.merge_router(existing, new_block)

    assert "# Hand-written header" in merged
    assert "# Hand-written footer" in merged
    assert "old rule" not in merged
    assert "no secrets in the repo" in merged


def test_content_digest_is_deterministic_and_sensitive_to_content() -> None:
    assert Provision.content_digest("a") == Provision.content_digest("a")
    assert Provision.content_digest("a") != Provision.content_digest("b")


def test_needs_write_true_when_no_existing_file() -> None:
    assert Provision.needs_write(None, Provision.render_block(spec())) is True


def test_needs_write_false_when_content_is_already_correct() -> None:
    rendered = Provision.render_block(spec())
    assert Provision.needs_write(rendered, rendered) is False


def test_needs_write_true_when_content_differs() -> None:
    rendered = Provision.render_block(spec())
    other = Provision.render_block(ProvisionSpec(("different",), ()))
    assert Provision.needs_write(other, rendered) is True


def test_merge_router_round_trips_to_an_identical_string() -> None:
    """The property re-provisioning idempotence depends on: merging a
    block into content that's already exactly that block must reproduce
    the same string byte for byte, or needs_write() will never see a
    match and re-provisioning an unchanged worktree will never be a
    no-op."""
    block = Provision.render_block(spec())
    assert Provision.merge_router(block, block) == block
    assert Provision.needs_write(block, Provision.merge_router(block, block)) is False


def test_merge_router_handles_tail_without_leading_newline() -> None:
    """When the tail after END_MARKER doesn't start with a newline,
    the tail is preserved as-is without stripping."""
    existing = f"prefix\n{Provision.BEGIN_MARKER}\nold\n{Provision.END_MARKER}Tail without newline"

    new_block = Provision.render_block(spec())
    merged = Provision.merge_router(existing, new_block)

    assert "Tail without newline" in merged
    assert "no secrets in the repo" in merged


def test_the_router_block_makes_the_task_prompt_win_over_the_published_context() -> None:
    """`.vibey/context/` in a worktree is whatever was last committed there, which in a real
    run was an earlier job's spec; the block must not send the engine to it as the authority."""
    block = Provision.render_block(ProvisionSpec(non_negotiables=(), plugins=()))

    assert "Your task prompt carries the brief for this work item" in block
    assert "where it disagrees with your task prompt, follow the task prompt" in block
    assert "See .vibey/context/ for the accepted spec" not in block


_BLOCK = f"{Provision.BEGIN_MARKER}\nvibey's block\n{Provision.END_MARKER}\n"
_THEIRS = f"{Provision.BEGIN_MARKER}\ncommitted by them\n{Provision.END_MARKER}\n"


@pytest.mark.parametrize("base", ["# Mine\n", "# Mine", f"# Mine\n\n{_THEIRS}"])
def test_restoring_a_merged_router_gives_back_the_base(base: str) -> None:
    assert Provision.restore_router(Provision.merge_router(base, _BLOCK), base) == base


def test_restoring_keeps_what_was_written_beside_the_block() -> None:
    edited = Provision.merge_router("# Mine\n", _BLOCK).replace("# Mine", "# Mine, edited")
    assert Provision.restore_router(edited, "# Mine\n") == "# Mine, edited\n"


def test_a_file_that_is_only_the_block_and_was_not_in_the_base_goes() -> None:
    assert Provision.restore_router(_BLOCK, None) is None


def test_a_file_without_a_block_is_left_alone() -> None:
    assert Provision.restore_router("# Theirs\n", "# Old\n") == "# Theirs\n"
