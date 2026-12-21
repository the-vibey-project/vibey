# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from pathlib import Path

from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.models.capacity_deferred import CapacityDeferred
from vibey.infrastructure.engine.models.claude_loop_result import ClaudeLoopResult
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.interfaces.claudeloop_process_interface import (
    ClaudeloopProcessInterface,
)
from vibey.infrastructure.engine.services.interfaces.worktree_files_interface import (
    WorktreeFilesInterface,
)


class ClaudeloopProcess(ClaudeloopProcessInterface):
    """Bounded ClaudeLoop subprocess boundary for live DESIGN work.

    Every invocation has explicit turn and dollar ceilings and disables automatic
    model escalation.  The executor is injected so command construction and run
    artifact parsing can be verified without launching or paying for a model run.
    """

    _RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")

    SpendRecorder = Callable[[int, float], Awaitable[None]]

    @staticmethod
    def _reported_run_id(stderr: str) -> str:
        for line in stderr.splitlines():
            if line.startswith("Run id:"):
                run_id = line.partition(":")[2].strip()
                if ClaudeloopProcess._RUN_ID.fullmatch(run_id):
                    return run_id
        raise RuntimeError("claudeloop did not report a run id")

    @staticmethod
    def _capacity_deferred(
        worktree_path: Path, stderr: str, files: WorktreeFilesInterface
    ) -> CapacityDeferred | None:
        try:
            run_id = ClaudeloopProcess._reported_run_id(stderr)
        except RuntimeError:
            return None
        events_path = (
            worktree_path
            / ClaudeloopLocalDescriptors.CLAUDELOOP.state_dir
            / "runs"
            / run_id
            / "events.jsonl"
        )
        text = files.read_text(events_path)
        if text is None:
            return None
        for line in reversed(text.splitlines()):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            payload = record.get("payload")
            if not isinstance(payload, dict) or payload.get("type") != "RateLimitEvent":
                continue
            reset = payload.get("resets_at")
            if payload.get("status") != "rejected" or not isinstance(reset, int | float):
                continue
            retry_at = datetime.fromtimestamp(reset, UTC)
            limit = str(payload.get("rate_limit_type", "provider"))
            detail = f"claudeloop {limit} capacity exhausted until {retry_at.isoformat()}"
            return CapacityDeferred(retry_at, detail)
        return None

    @staticmethod
    def _reported_structured_result(
        worktree_path: Path, stderr: str, files: WorktreeFilesInterface
    ) -> ClaudeLoopResult | None:
        try:
            run_id = ClaudeloopProcess._reported_run_id(stderr)
        except RuntimeError:
            return None
        run_dir = worktree_path / ClaudeloopLocalDescriptors.CLAUDELOOP.state_dir / "runs" / run_id
        response = ClaudeloopProcess._last_response(run_dir / "events.jsonl", files)
        if not ClaudeloopProcess._looks_structured(response):
            return None
        return ClaudeLoopResult(run_id, run_dir, response)

    @staticmethod
    def _run_spend(events_path: Path, files: WorktreeFilesInterface) -> tuple[int, float]:
        """Turns and dollars from a run's events.jsonl.

        Deliberately reads the same file `_last_response` does: the cost was
        always there, one line away from the text the design path took. Events
        that carry no usable cost count as turns with zero dollars rather than
        failing the read -- a run whose accounting is partial must still report
        the turns it took.
        """
        text = files.read_text(events_path)
        if text is None:
            return 0, 0.0
        turns = 0
        dollars = 0.0
        for line in text.splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("event_type") != "turn.completed":
                continue
            turns += 1
            payload = record.get("payload")
            cost = payload.get("cost_usd") if isinstance(payload, dict) else None
            if isinstance(cost, int | float) and not isinstance(cost, bool):
                dollars += float(cost)
        return turns, dollars

    @staticmethod
    def _last_response(events_path: Path, files: WorktreeFilesInterface) -> str:
        text = files.read_text(events_path)
        if text is None:
            return ""
        for line in reversed(text.splitlines()):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            payload = record.get("payload")
            if not isinstance(payload, dict):
                continue
            event_type = record.get("event_type")
            if event_type == "chatter.assistant" and isinstance(payload.get("text"), str):
                return str(payload["text"])
            if (
                event_type == "sdk.message"
                and payload.get("type") == "ResultMessage"
                and isinstance(payload.get("result"), str)
            ):
                return str(payload["result"])
        return ""

    @staticmethod
    def _find_reusable_result(
        spec: RunSpec, files: WorktreeFilesInterface, *, contained: bool
    ) -> ClaudeLoopResult | None:
        runs_root = spec.worktree_path / ClaudeloopLocalDescriptors.CLAUDELOOP.state_dir / "runs"
        # `resolve()` follows links, and in a container the session can plant them: the plan path
        # in its meta.json is compared as written, and the read below follows none.
        plans_root = spec.worktree_path / ".vibey" / "plans"
        plans_root = plans_root.absolute() if contained else plans_root.resolve()
        if not runs_root.is_dir():
            return None
        for run_dir in sorted(runs_root.iterdir(), reverse=True):
            if not run_dir.is_dir() or not ClaudeloopProcess._RUN_ID.fullmatch(run_dir.name):
                continue
            try:
                meta_text = files.read_text(run_dir / "meta.json")
                if meta_text is None:
                    continue
                meta = json.loads(meta_text)
                written = Path(str(meta["plan_path"]))
                plan = Path(os.path.abspath(written)) if contained else written.resolve()
                if not plan.is_relative_to(plans_root) or files.read_text(plan) != spec.prompt:
                    continue
            except (KeyError, json.JSONDecodeError, OSError):
                continue
            events_path = run_dir / "events.jsonl"
            response = ClaudeloopProcess._last_response(events_path, files)
            if ClaudeloopProcess._looks_structured(response):
                turns, dollars = ClaudeloopProcess._run_spend(events_path, files)
                return ClaudeLoopResult(run_dir.name, run_dir, response, turns, dollars)
        return None

    @staticmethod
    def _looks_structured(response: str) -> bool:
        stripped = response.lstrip()
        candidate = stripped
        fence = stripped.find("```json")
        if fence >= 0:
            closing_fence = stripped.find("```", fence + 7)
            if closing_fence < 0:
                return False
            candidate = stripped[fence + 7 : closing_fence].strip()
        try:
            return isinstance(json.loads(candidate), dict)
        except json.JSONDecodeError:
            return False
