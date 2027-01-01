# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Live ClaudeLoop implementation of the WorkPlanProducer port.

Modeled on ClaudeLoopDesignProvider: model text crosses this boundary only
through strict JSON decoders, and a structurally invalid decomposition
fails fast here (with the violation named) rather than surviving to
confuse the handler -- BuildDecomposeHandler re-validates independently,
but a producer that ships known-bad output would waste a whole job attempt
learning what this module can already see.

The decoders are `design_json.WorkPlanDecoder`, shared with the sovereign
producer, so both refuse a malformed plan for the same reasons.
"""

import json
from pathlib import Path
from uuid import uuid4

from vibey.application.engine.contracts.run_spec import RunSpec
from vibey.application.engine.services.interfaces.checkout_view_interface import (
    CheckoutViewInterface,
)
from vibey.domain.engine.models.declared_runner import DeclaredRunner
from vibey.domain.engine.models.effort import Effort
from vibey.domain.engine.models.isolation_level import IsolationLevel
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.declared_runner_rules import DeclaredRunnerRules
from vibey.domain.engine.services.design_spec import DesignSpec
from vibey.domain.engine.services.repository_layout import RepositoryLayout
from vibey.infrastructure.engine.services.claude_loop_reply_reader import ClaudeLoopReplyReader
from vibey.infrastructure.engine.services.interfaces.bounded_claude_loop_interface import (
    BoundedClaudeLoopInterface,
)
from vibey.infrastructure.engine.services.interfaces.claude_loop_work_plan_producer_interface import (
    ClaudeLoopWorkPlanProducerInterface,
)
from vibey.infrastructure.engine.services.interfaces.tracked_files_interface import (
    TrackedFilesInterface,
)
from vibey.infrastructure.engine.services.interfaces.work_plan_decoder_interface import (
    WorkPlanDecoderInterface,
)
from vibey.infrastructure.engine.services.tracked_files import TrackedFiles
from vibey.infrastructure.engine.services.work_plan_decoder import WorkPlanDecoder


class ClaudeLoopWorkPlanProducer(ClaudeLoopWorkPlanProducerInterface):
    def __init__(
        self,
        *,
        process: BoundedClaudeLoopInterface,
        worktree_path: Path,
        decoder: WorkPlanDecoderInterface | None = None,
        isolation: IsolationLevel = IsolationLevel.WORKTREE,
        declared: DeclaredRunner = DeclaredRunner(),
        tracked: TrackedFilesInterface | None = None,
    ) -> None:
        self._declared = declared
        self._tracked = tracked or TrackedFiles()
        self._reader = ClaudeLoopReplyReader(process)
        self._worktree_path = worktree_path
        self._isolation = isolation
        self._decoder = decoder if decoder is not None else WorkPlanDecoder()

    def _verification_rule(self) -> str:
        if self._declared.declared:
            return DeclaredRunnerRules().plan_rule(self._declared)
        return (
            "Every verification command must be self-contained and pass in a clean checkout "
            "with nothing installed (no pip install, no network); prefer one pytest suite "
            "under tests/ shared by all items over inventing per-item test styles."
        )

    async def _layout(self) -> str:
        """What the repository holds, given to a planner that reads no files itself: without
        it every path in files_touched_hint is a guess."""
        layout = RepositoryLayout().describe(await self._tracked.of(self._worktree_path))
        if not layout:
            return ""
        return (
            "\nThe repository's tracked files, one directory per line. In files_touched_hint, "
            "name the existing file where one already does the job, and put a new file where "
            f"files of its kind already live:\n{layout}"
        )

    async def decompose(
        self, spec: DesignSpec, *, checkout: CheckoutViewInterface | None = None
    ) -> tuple[WorkItem, ...]:
        # `checkout` is not consulted here: this producer answers in one turn and has no
        # re-ask to spend on it. BuildDecomposeHandler judges the plan's file references
        # against the same checkout, and the prompt states the rule.
        prompt = (
            "Decompose this accepted design spec into a dependency-ordered work-item graph. "
            "The FIRST item must be the walking skeleton, with no dependencies. Every "
            "acceptance criterion must appear in at least one item's acceptance_ids, and "
            "every item's verification.criteria_checked must be non-empty. Items must be "
            "ordered so every dependency precedes its dependents. Every item_id must be "
            'lowercase alphanumeric with hyphens (e.g. "ws", "cli-parsing") -- it '
            "becomes a git branch name. Do not add depends_on because two items change the same file: vibey orders "
            "those itself, and lets registry files (route tables, mocks, schema snapshots) "
            "be edited in parallel. Use depends_on only where an item needs another's code: "
            "items with no dependency can be built at the same time. "
            "An item whose result a person sees must list in files_touched_hint the "
            "screen or route file that reaches it, if this repository has screens. "
            + self._verification_rule()
            + " A verification command may run or read only "
            "files that already exist in the repository, or that this item or an item it "
            "depends on creates and lists in files_touched_hint; verification commands "
            "check the work, never perform it, and must run unchanged on macOS and Linux. "
            "Do not inspect files; "
            "answer immediately in this first turn. Name each item's feature set in epic "
            "(a short phrase); items that serve one feature set share the name and are "
            "listed together. Return only JSON with shape "
            '{"items":[{"item_id":str,"title":str,"acceptance_ids":[str],'
            '"depends_on":[str],"est_effort":"trivial|low|standard|high|max",'
            '"files_touched_hint":[str],"epic":str,'
            '"verification":{"commands":[str],"criteria_checked":[str]}}]}.\n'
            f"Spec: {json.dumps(self._decoder.spec_json(spec), default=str)}"
            f"{await self._layout()}"
        )
        data = await self._reader.ask(
            RunSpec(
                run_id=uuid4(),
                worktree_path=self._worktree_path,
                prompt=prompt,
                effort=Effort.STANDARD,
                isolation=self._isolation,
            )
        )
        items = self._decoder.items(data.get("items"))
        # Caught live: the model returned ids like "WI-01" despite the prompt, so ids
        # are normalised on decode -- and two that normalise to one must be refused
        # here, before they become one branch.
        self._decoder.require_unique(items)
        self._decoder.require_valid(items, [criterion.criterion_id for criterion in spec.criteria])
        return items
