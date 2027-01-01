# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ClaudeLoopWorkPlanProducer: strict-JSON decoding and fail-fast validation."""

import json
from pathlib import Path

import pytest

from tests.fakes.engines import ScriptedBoundedLoop
from vibey.domain.engine.models.acceptance_criterion import AcceptanceCriterion
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.infrastructure.engine.services.claude_loop_work_plan_producer import (
    ClaudeLoopWorkPlanProducer,
)
from vibey.infrastructure.engine.services.clean_git_env_subprocess_executor import (
    CleanGitEnvSubprocessExecutor,
)
from vibey.infrastructure.engine.services.interfaces.work_plan_decoder_interface import (
    WorkPlanDecoderInterface,
)
from vibey.infrastructure.engine.services.work_plan_decoder import WorkPlanDecoder


def _spec() -> DesignSpec:
    return DesignSpec(
        objective="a greeter",
        constraints=(),
        non_goals=(),
        criteria=(
            AcceptanceCriterion(
                criterion_id="AC-1",
                given="a name",
                when="greet runs",
                then="a greeting returns",
                fit="exact match",
            ),
        ),
        nfrs=(),
        walking_skeleton="greet() end to end",
    )


def _valid_items() -> str:
    return json.dumps(
        {
            "items": [
                {
                    "item_id": "ws",
                    "title": "walking skeleton",
                    "acceptance_ids": ["AC-1"],
                    "depends_on": [],
                    "est_effort": "standard",
                    "verification": {"commands": ["pytest -q"], "criteria_checked": ["AC-1"]},
                },
                {
                    "item_id": "item-1",
                    "title": "full greeting",
                    "acceptance_ids": ["AC-1"],
                    "depends_on": ["ws"],
                    "est_effort": "low",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                },
            ]
        }
    )


async def test_decompose_decodes_a_valid_item_graph(tmp_path: Path) -> None:
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([_valid_items()]), worktree_path=tmp_path
    )

    items = await producer.decompose(_spec())

    assert [item.item_id for item in items] == ["ws", "item-1"]
    assert items[0].depends_on == ()
    assert items[0].est_effort is Effort.STANDARD
    assert items[1].depends_on == ("ws",)
    assert items[1].verification.criteria_checked == ("AC-1",)


async def test_decompose_rejects_missing_or_empty_items(tmp_path: Path) -> None:
    for payload in ('{"items": []}', '{"nope": 1}'):
        producer = ClaudeLoopWorkPlanProducer(
            process=ScriptedBoundedLoop([payload]), worktree_path=tmp_path
        )
        with pytest.raises(ValueError, match="non-empty items list"):
            await producer.decompose(_spec())


async def test_decompose_rejects_non_object_items_and_missing_keys(tmp_path: Path) -> None:
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop(['{"items": ["not-an-object"]}']), worktree_path=tmp_path
    )
    with pytest.raises(ValueError, match="must be an object"):
        await producer.decompose(_spec())

    missing_key = json.dumps({"items": [{"title": "no id"}]})
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([missing_key]), worktree_path=tmp_path
    )
    with pytest.raises(ValueError, match="missing item_id"):
        await producer.decompose(_spec())


async def test_decompose_rejects_bad_verification_and_list_shapes(tmp_path: Path) -> None:
    bad_verification = json.dumps(
        {"items": [{"item_id": "ws", "title": "x", "verification": "nope"}]}
    )
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([bad_verification]), worktree_path=tmp_path
    )
    with pytest.raises(ValueError, match="verification must be an object"):
        await producer.decompose(_spec())

    bad_list = json.dumps({"items": [{"item_id": "ws", "title": "x", "acceptance_ids": "AC-1"}]})
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([bad_list]), worktree_path=tmp_path
    )
    with pytest.raises(ValueError, match="expected a list"):
        await producer.decompose(_spec())


async def test_decompose_fails_fast_on_a_structurally_invalid_graph(tmp_path: Path) -> None:
    """The model mapped no criteria and gave the skeleton a dependency --
    the producer names the violations instead of shipping them onward."""
    invalid = json.dumps(
        {
            "items": [
                {
                    "item_id": "ws",
                    "title": "skeleton",
                    "acceptance_ids": [],
                    "depends_on": ["item-1"],
                    "est_effort": "low",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                },
                {
                    "item_id": "item-1",
                    "title": "thing",
                    "acceptance_ids": [],
                    "depends_on": [],
                    "est_effort": "low",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                },
            ]
        }
    )
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([invalid]), worktree_path=tmp_path
    )

    with pytest.raises(ValueError, match="invalid decomposition"):
        await producer.decompose(_spec())


async def test_decompose_normalizes_model_ids_to_the_worktree_shape(tmp_path: Path) -> None:
    """Caught live: the model returned "WI-01"-style ids and every
    implement attempt died on worktree-id validation, burning the ladder."""
    payload = json.dumps(
        {
            "items": [
                {
                    "item_id": "WS",
                    "title": "walking skeleton",
                    "acceptance_ids": ["AC-1"],
                    "depends_on": [],
                    "est_effort": "standard",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                },
                {
                    "item_id": "WI_01: CLI parsing",
                    "title": "cli parsing",
                    "acceptance_ids": ["AC-1"],
                    "depends_on": ["WS"],
                    "est_effort": "low",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                },
            ]
        }
    )
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([payload]), worktree_path=tmp_path
    )

    items = await producer.decompose(_spec())

    assert [item.item_id for item in items] == ["ws", "wi-01-cli-parsing"]
    assert items[1].depends_on == ("ws",)


async def test_decompose_rejects_ids_that_collide_or_vanish_after_normalization(
    tmp_path: Path,
) -> None:
    colliding = json.dumps(
        {
            "items": [
                {
                    "item_id": "WS",
                    "title": "skeleton",
                    "acceptance_ids": ["AC-1"],
                    "depends_on": [],
                    "est_effort": "low",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                },
                {
                    "item_id": "ws",
                    "title": "duplicate",
                    "acceptance_ids": ["AC-1"],
                    "depends_on": [],
                    "est_effort": "low",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                },
            ]
        }
    )
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([colliding]), worktree_path=tmp_path
    )
    with pytest.raises(ValueError, match="duplicate item id"):
        await producer.decompose(_spec())

    vanishing = json.dumps(
        {
            "items": [
                {
                    "item_id": "***",
                    "title": "nothing left",
                    "acceptance_ids": ["AC-1"],
                    "depends_on": [],
                    "est_effort": "low",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                }
            ]
        }
    )
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([vanishing]), worktree_path=tmp_path
    )
    with pytest.raises(ValueError, match="normalizes to nothing"):
        await producer.decompose(_spec())


async def test_decompose_prompt_carries_the_verification_house_rules(tmp_path: Path) -> None:
    """Engines invented per-item verification styles and root-level test
    stubs live; the prompt must pin the expectations."""
    process = ScriptedBoundedLoop([_valid_items()])
    producer = ClaudeLoopWorkPlanProducer(process=process, worktree_path=tmp_path)

    await producer.decompose(_spec())

    (call,) = process.calls
    prompt = call[0].prompt
    assert "self-contained" in prompt
    assert "clean checkout" in prompt
    assert "tests/" in prompt
    # Selah #49: told to chain same-file items, a planner chained 14 of 16 on two registries.
    assert "Do not add depends_on because two items change the same file" in prompt
    assert "MUST be chained" not in prompt
    assert "becomes a git branch name. Do not add" in prompt
    assert "can be built at the same time" in prompt


async def test_decompose_names_an_unknown_effort_rather_than_a_missing_key(
    tmp_path: Path,
) -> None:
    """The shared decoder used to let `Effort["BOGUS"]`'s KeyError reach the missing-key
    handler, reporting an item "missing BOGUS" -- a key nobody asked for."""
    payload = json.dumps(
        {
            "items": [
                {
                    "item_id": "ws",
                    "title": "skeleton",
                    "acceptance_ids": ["AC-1"],
                    "est_effort": "enormous",
                    "verification": {"commands": [], "criteria_checked": ["AC-1"]},
                }
            ]
        }
    )
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([payload]), worktree_path=tmp_path
    )
    with pytest.raises(ValueError, match="unknown est_effort 'enormous'"):
        await producer.decompose(_spec())


async def test_decompose_goes_through_the_shared_decoder(tmp_path: Path) -> None:
    """The paid and sovereign producers decode through one WorkPlanDecoder (ADR-0027:
    decoders are shared), and the paid one takes it at its seam."""

    class CountingDecoder(WorkPlanDecoder):
        def __init__(self) -> None:
            self.validated = 0

        def require_valid(self, items, criteria_ids, *, strict=False):  # type: ignore[no-untyped-def]
            self.validated += 1
            assert strict is False  # the paid path keeps its own, looser, contract
            super().require_valid(items, criteria_ids, strict=strict)

    decoder = CountingDecoder()
    producer = ClaudeLoopWorkPlanProducer(
        process=ScriptedBoundedLoop([_valid_items()]), worktree_path=tmp_path, decoder=decoder
    )

    await producer.decompose(_spec())

    assert decoder.validated == 1
    assert isinstance(
        ClaudeLoopWorkPlanProducer(
            process=ScriptedBoundedLoop([]), worktree_path=tmp_path
        )._decoder,
        WorkPlanDecoderInterface,
    )


def test_the_shared_decoder_reports_an_empty_plan_rather_than_indexing_it() -> None:
    assert WorkPlanDecoder().violations((), ["AC-1"]) == ("decomposition produced no work items",)
    assert WorkPlanDecoder().violations((), ["AC-1"], strict=True) == (
        "decomposition produced no work items",
    )


async def test_the_decomposer_asks_its_process_for_the_isolation_it_was_given(
    tmp_path: Path,
) -> None:
    from vibey.domain.engine.models.isolation_level import IsolationLevel

    process = ScriptedBoundedLoop(["not json"] * 2)
    producer = ClaudeLoopWorkPlanProducer(
        process=process, worktree_path=tmp_path, isolation=IsolationLevel.CONTAINER
    )
    with pytest.raises(ValueError):
        await producer.decompose(_spec())
    assert process.calls[0][0].isolation is IsolationLevel.CONTAINER


async def test_the_prompt_states_what_the_project_declares(tmp_path: Path) -> None:
    loop = ScriptedBoundedLoop([_valid_items()])
    producer = ClaudeLoopWorkPlanProducer(
        process=loop,
        worktree_path=tmp_path,
        declared=DeclaredRunner(test_command="uv run pytest", working_directory="backend"),
    )

    await producer.decompose(_spec())

    prompt = loop.calls[0][0].prompt
    assert "`uv run pytest`" in prompt and "`backend/`" in prompt
    assert "nothing installed" not in prompt and "one pytest suite" not in prompt


async def test_the_planner_is_shown_what_the_repository_holds(tmp_path: Path) -> None:
    await _git(tmp_path, "init", "-q")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "feed.tsx").write_text("x")
    await _git(tmp_path, "add", "app/feed.tsx")
    process = ScriptedBoundedLoop([_valid_items()])

    await ClaudeLoopWorkPlanProducer(process=process, worktree_path=tmp_path).decompose(_spec())

    assert "\napp/ feed.tsx" in process.calls[0][0].prompt


async def _git(root: Path, *argv: str) -> None:
    result = await CleanGitEnvSubprocessExecutor().execute(("git", "-C", str(root), *argv))
    assert result.returncode == 0, result.stderr
