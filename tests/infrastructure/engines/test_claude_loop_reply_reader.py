# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every DESIGN and DECOMPOSE call reads a marked reply, and keeps one it cannot read."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.fakes.engines import ScriptedBoundedLoop
from tests.fakes.host import FakeCommandExecutor
from vibey.application.engine.models.design_stage import DesignStage
from vibey.application.engine.models.model_reply_unreadable import ModelReplyUnreadable
from vibey.infrastructure.engine.models.claude_loop_result import ClaudeLoopResult
from vibey.infrastructure.engine.services.claude_loop_design_provider import (
    ClaudeLoopDesignProvider,
)
from vibey.infrastructure.engine.services.claude_loop_process import ClaudeLoopProcess

TAIL = '\n\nCLAUDELOOP_TASK_FULLY_COMPLETE\n{"complete": true, "summary": "s"}'
QUESTIONS = {"questions": [{"question_id": "q", "text": "t?", "default": "d", "blocking": False}]}


def _provider(tmp_path: Path, reply: str) -> ClaudeLoopDesignProvider:
    return ClaudeLoopDesignProvider(process=ScriptedBoundedLoop([reply]), worktree_path=tmp_path)


async def test_questions_are_read_past_the_marker(tmp_path: Path) -> None:
    provider = _provider(tmp_path, json.dumps(QUESTIONS) + TAIL)

    batch = await provider.batch(DesignStage.CONTEXT_FREE, [])

    assert [q.question_id for q in batch.questions] == ["q"]


async def test_research_is_read_past_the_marker(tmp_path: Path) -> None:
    reply = json.dumps({"title": "t", "source": "s", "content": "c"}) + TAIL

    assert (await _provider(tmp_path, reply).research("x")).title == "t"


async def test_synthesis_is_read_past_the_marker(tmp_path: Path) -> None:
    reply = json.dumps({"objective": "o", "criteria": [], "walking_skeleton": "w"}) + TAIL

    assert (await _provider(tmp_path, reply).synthesize([])).objective == "o"


async def test_the_model_is_told_once_what_was_wrong(tmp_path: Path) -> None:
    good = json.dumps({"title": "t", "source": "s", "content": "c"}) + TAIL
    loop = ScriptedBoundedLoop(["I could not do it.", good])
    provider = ClaudeLoopDesignProvider(process=loop, worktree_path=tmp_path)

    assert (await provider.research("x")).title == "t"

    (first, _), (second, searched) = loop.calls
    assert second.run_id != first.run_id and searched
    assert second.prompt.startswith(first.prompt)
    assert "did not return valid JSON" in second.prompt
    assert second.prompt.endswith("I could not do it.")


async def test_two_unreadable_replies_stop_and_are_kept(tmp_path: Path) -> None:
    loop = ScriptedBoundedLoop(["nope", "still nope"])
    provider = ClaudeLoopDesignProvider(process=loop, worktree_path=tmp_path)
    runs = tmp_path / ".claudeloop/runs"

    with pytest.raises(ModelReplyUnreadable) as refused:
        await provider.research("x")

    said = str(refused.value)
    for name, reply in (("run-1", "nope"), ("run-2", "still nope")):
        kept = runs / name / "unparsed-reply.txt"
        assert str(kept) in said
        assert kept.read_text(encoding="utf-8") == reply
    assert len(loop.calls) == 2


def test_the_process_keeps_a_reply_beside_its_run(tmp_path: Path) -> None:
    process = ClaudeLoopProcess(
        executor=FakeCommandExecutor(on_path=()), max_turns=1, max_dollars=1
    )
    run_dir = tmp_path / ".claudeloop/runs/r"
    result = ClaudeLoopResult("r", run_dir, "not json")

    kept = process.keep_reply(tmp_path, result)

    assert kept == run_dir / "unparsed-reply.txt"
    assert kept.read_text(encoding="utf-8") == "not json"
