# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from fnmatch import fnmatchcase
from heapq import heapify, heappop, heappush

from vibey.domain.engine.models.build_config import BuildConfig
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.interfaces.decomposition_planner_interface import (
    DecompositionPlannerInterface,
)
from vibey.domain.engine.services.interfaces.planned_item_interface import PlannedItemInterface


class DecompositionPlanner(DecompositionPlannerInterface):
    """Judges a decomposition as a whole, then puts it in dependency order.

    Holds no state between calls, only the project's `[build]` shared-file settings; a
    deployment that wants different rules substitutes its own at the
    `DecompositionPlannerInterface` seam rather than editing this.
    """

    def __init__(
        self,
        *,
        shared_file_items: int = BuildConfig.DEFAULT_SHARED_FILE_ITEMS,
        shared_files: Sequence[str] = (),
    ) -> None:
        self._shared_file_items = shared_file_items
        self._shared_files = tuple(shared_files)

    def violations(
        self,
        items: Sequence[PlannedItemInterface],
        *,
        criteria_ids: Sequence[str],
        walking_skeleton_item_id: str,
    ) -> tuple[str, ...]:
        """Returns every violation, each named; empty means the decomposition
        can enter BUILD."""
        violations: list[str] = []

        ids = [item.item_id for item in items]
        duplicates = {item_id for item_id in ids if ids.count(item_id) > 1}
        if duplicates:
            violations.append(f"duplicate item_id(s): {', '.join(sorted(duplicates))}")

        known_ids = set(ids)
        for item in items:
            for dep in item.depends_on:
                if dep not in known_ids:
                    violations.append(f"item {item.item_id!r} depends on unknown item {dep!r}")

        violations.extend(self._cycles(items))

        mapped = {acceptance_id for item in items for acceptance_id in item.acceptance_ids}
        unmapped = [criterion_id for criterion_id in criteria_ids if criterion_id not in mapped]
        if unmapped:
            violations.append(
                f"{len(unmapped)} acceptance criterion/criteria unmapped: {', '.join(unmapped)}"
            )

        skeleton = next((item for item in items if item.item_id == walking_skeleton_item_id), None)
        if skeleton is None:
            violations.append(f"walking skeleton item {walking_skeleton_item_id!r} not found")
        elif skeleton.depends_on:
            violations.append(
                f"walking skeleton item {walking_skeleton_item_id!r} must have no "
                f"dependencies, has {len(skeleton.depends_on)}"
            )

        return tuple(violations)

    def in_dependency_order[ItemT: PlannedItemInterface](
        self, items: Sequence[ItemT]
    ) -> tuple[ItemT, ...]:
        """The same items, every dependency before its dependents.

        Stable: of the items ready at any point, the one the producer listed
        first goes next, so an already-ordered plan comes back unchanged and
        the walking skeleton -- listed first, depending on nothing -- stays
        first. Defined only for a plan `violations` accepts; a cycle raises
        ValueError rather than returning part of the plan.
        """
        position = {item.item_id: index for index, item in enumerate(items)}
        waits_for = [
            {position[dep] for dep in item.depends_on if dep in position} for item in items
        ]
        dependents: list[list[int]] = [[] for _ in items]
        for index, deps in enumerate(waits_for):
            for dep in deps:
                dependents[dep].append(index)
        outstanding = [len(deps) for deps in waits_for]

        ready = [index for index, count in enumerate(outstanding) if count == 0]
        heapify(ready)
        order: list[int] = []
        while ready:
            index = heappop(ready)
            order.append(index)
            for dependent in dependents[index]:
                outstanding[dependent] -= 1
                if outstanding[dependent] == 0:
                    heappush(ready, dependent)

        if len(order) != len(items):
            raise ValueError(
                "decomposition cannot be put in dependency order: it has a dependency "
                "cycle (violations() names it)"
            )
        return tuple(items[index] for index in order)

    def serialized(
        self, items: Sequence[WorkItem], *, walking_skeleton_item_id: str
    ) -> tuple[WorkItem, ...]:
        """The plan with the merges it would lose made sequential: every item is built on the
        walking skeleton, and items planning the same file are built one after another.

        A file many items plan -- a route table, a registry of mocks -- is one each adds a
        line to: chaining on it put 21 of 24 items in one line. It, and a declared
        `shared_files` pattern, chain nothing; a merge that does conflict is repaired.

        Takes a plan already in dependency order, so a dependency only ever points back up
        the list and no cycle can be made.
        """
        planned = Counter(path for item in items for path in set(item.files_touched_hint))
        shared = {
            path
            for path, count in planned.items()
            if count > self._shared_file_items
            or any(fnmatchcase(path, pattern) for pattern in self._shared_files)
        }
        behind: dict[str, set[str]] = {}
        serialized: list[WorkItem] = []
        for item in items:
            needed = list(item.depends_on)
            wanted = [
                earlier.item_id
                for earlier in serialized
                if earlier.item_id == walking_skeleton_item_id
                or set(earlier.files_touched_hint) & set(item.files_touched_hint) - shared
            ]
            # Nearest first, so one edge to an item covers everything it was built on.
            reached = set(needed).union(*(behind.get(dep, set()) for dep in needed))
            added: list[str] = []
            for dep in reversed(wanted):
                if dep not in reached:
                    added.append(dep)
                    reached |= {dep, *behind.get(dep, set())}
            needed += reversed(added)
            behind[item.item_id] = reached
            why: list[tuple[str, str]] = []
            for earlier in serialized:
                if earlier.item_id not in added:
                    continue
                files = set(earlier.files_touched_hint) & set(item.files_touched_hint) - shared
                why.append((earlier.item_id, ", ".join(sorted(files)) or "walking skeleton"))
            serialized.append(replace(item, depends_on=tuple(needed), depends_why=tuple(why)))
        return tuple(serialized)

    def _cycles(self, items: Sequence[PlannedItemInterface]) -> list[str]:
        """One violation per group of items that wait on each other -- a
        strongly connected component, found by mutual reachability, which is
        plenty for a plan of tens of items. Unknown dependencies are ignored
        here; they are reported as unknown, not as cycles."""
        known = {item.item_id for item in items}
        graph = {
            item.item_id: tuple(dep for dep in item.depends_on if dep in known) for item in items
        }
        reach = {item_id: self._reachable(item_id, graph) for item_id in graph}
        cyclic = [item_id for item_id in graph if item_id in reach[item_id]]

        violations: list[str] = []
        reported: set[str] = set()
        for item_id in cyclic:
            if item_id in reported:
                continue
            group = [
                other for other in cyclic if other in reach[item_id] and item_id in reach[other]
            ]
            reported.update(group)
            if len(group) == 1:
                violations.append(f"item {item_id!r} depends on itself")
            else:
                violations.append(
                    f"dependency cycle: items {', '.join(repr(i) for i in group)} "
                    "wait on each other, so none of them can ever start"
                )
        return violations

    def _reachable(self, start: str, graph: dict[str, tuple[str, ...]]) -> set[str]:
        """Every item reachable from `start` by one or more dependency edges."""
        seen: set[str] = set()
        stack = list(graph[start])
        while stack:
            node = stack.pop()
            if node not in seen:
                seen.add(node)
                stack.extend(graph[node])
        return seen
