# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace

from vibey.domain.engine.models.verification_spec import VerificationSpec
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.decomposition_planner import DecompositionPlanner
from vibey.domain.engine.services.interfaces.engine_plan_interface import EnginePlanInterface


class EnginePlan(EnginePlanInterface):
    """BUILD decomposition: the work-item graph and its two structural rules
    (M6 task 6.1), per phase-protocols.md section 2.1.

    `build.decompose` turns an accepted spec into a dependency-ordered work-item
    graph. Two rules are checked structurally, not left to the decomposer's
    judgment:

    1. Every acceptance criterion maps to >= 1 work item. An unmapped criterion
       is a decomposition bug and fails the job.
    2. The walking skeleton has no dependencies. It goes first, alone, and must
       go green before anything else starts.

    Both, and the graph's own soundness (unique ids, known dependencies, no
    cycle), are judged over the WHOLE plan before any of it is enqueued: a plan
    checked item by item is only found wrong after part of it has been acted on.
    A sound plan is then put into dependency order here, so the order a producer
    happened to list its items in is never load-bearing.
    """

    @staticmethod
    def fold_verification_only(items: Sequence[WorkItem]) -> tuple[WorkItem, ...]:
        """Absorbs every item that builds nothing into the item it verifies.

        An item whose `files_touched_hint` is empty writes no file: it can only restate checks
        every item's own verification already runs (typecheck, lint, tests, build). Handed to an
        engine it is a session with nothing to build and, for a dependent, nothing yet to look
        at, which is how a local model spent 55 turns searching for routes the item before it
        had not integrated. So its criteria and checks move to the dependency listed last, which
        also inherits what the folded item waited for, and whatever depended on the folded item
        depends on that dependency instead. An item with no file and no known dependency stays
        (the plan check names it). How many criteria the absorbing item ends up with is not
        limited: how many items a plan has is the planner's judgment of the spec.
        """
        kept: list[WorkItem] = []
        folded_into: dict[str, str] = {}
        for original in items:
            depends_on = EnginePlan._unique(
                folded_into.get(dep, dep) for dep in original.depends_on
            )
            item = (
                original
                if depends_on == original.depends_on
                else replace(original, depends_on=depends_on)
            )
            target = EnginePlan._last_listed(kept, depends_on)
            if any(path.strip() for path in item.files_touched_hint) or target is None:
                kept.append(item)
                continue
            folded_into[item.item_id] = target.item_id
            kept[kept.index(target)] = EnginePlan._absorbing(target, item)
        return tuple(kept)

    @staticmethod
    def _unique(values: Iterable[str]) -> tuple[str, ...]:
        return tuple(dict.fromkeys(values))

    @staticmethod
    def _last_listed(kept: Sequence[WorkItem], depends_on: Sequence[str]) -> WorkItem | None:
        """The item among `kept` that `depends_on` names and that was listed last."""
        named = [item for item in kept if item.item_id in depends_on]
        return named[-1] if named else None

    @staticmethod
    def _absorbing(target: WorkItem, folded: WorkItem) -> WorkItem:
        waits_for = EnginePlan._unique(
            dep for dep in (*target.depends_on, *folded.depends_on) if dep != target.item_id
        )
        return replace(
            target,
            acceptance_ids=EnginePlan._unique((*target.acceptance_ids, *folded.acceptance_ids)),
            depends_on=waits_for,
            verification=VerificationSpec(
                commands=EnginePlan._unique(
                    (*target.verification.commands, *folded.verification.commands)
                ),
                criteria_checked=EnginePlan._unique(
                    (*target.verification.criteria_checked, *folded.verification.criteria_checked)
                ),
            ),
        )

    @classmethod
    @functools.cache
    def decomposition_planner(cls) -> DecompositionPlanner:
        return DecompositionPlanner()

    @staticmethod
    def validate_decomposition(
        items: Sequence[WorkItem],
        *,
        criteria_ids: Sequence[str],
        walking_skeleton_item_id: str,
    ) -> tuple[str, ...]:
        """Returns violations; empty means the decomposition can enter BUILD.

        A module-level function on purpose, and only as a facade over
        `DecompositionPlanner.violations`, where the rules now live (ADR-0016):
        the work-plan producers call this name to refuse a bad plan before
        returning it, and moving a seam out from under its callers is churn,
        not convergence.
        """
        return EnginePlan.decomposition_planner().violations(
            items, criteria_ids=criteria_ids, walking_skeleton_item_id=walking_skeleton_item_id
        )

    _LANES_PER_ENGINE = 2

    @staticmethod
    def build_parallelism(
        *, asked: int, engines: int | None, config_parallelism: int | None, cpu_count: int
    ) -> tuple[int, str]:
        """The lanes a worker runs, and what cut them below `asked` (empty when nothing did).

        `asked` is `--parallelism`. One project's lanes are capped at
        `[phases.build] parallelism` when declared, else two per engine; `engines` is
        None for a worker serving every project, which has no such cap. The CPUs cap both.
        """
        limits = [(cpu_count, f"this machine has {cpu_count} CPUs")]
        if config_parallelism is not None:
            declared = f"[phases.build] parallelism = {config_parallelism}"
            limits.append((config_parallelism, declared))
        elif engines is not None:
            limits.append(
                (
                    engines * EnginePlan._LANES_PER_ENGINE,
                    "two lanes per engine; set [phases.build] parallelism to run more",
                )
            )
        limit, why = min(limits, key=lambda found: found[0])
        if limit >= asked:
            return max(1, asked), ""
        return max(1, limit), why

    @staticmethod
    def declared_parallelism(config: Mapping[str, object]) -> int | None:
        """`[phases.build] parallelism` from a project's config, or None when unset."""
        phases = config.get("phases")
        build = phases.get("build") if isinstance(phases, Mapping) else None
        value = build.get("parallelism") if isinstance(build, Mapping) else None
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("phases.build.parallelism must be a whole number, at least 1")
        return value
