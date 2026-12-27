# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import replace

from vibey.domain.engine.models._draft import _Draft
from vibey.domain.engine.models.slice_layer import SliceLayer
from vibey.domain.engine.models.slice_node import SliceNode
from vibey.domain.engine.models.work_item import WorkItem
from vibey.domain.engine.services.interfaces.auto_slicer_interface import AutoSlicerInterface
from vibey.domain.engine.services.slice_plan import SlicePlan
from vibey.domain.engine.services.slicing import Slicing


class AutoSlicer(AutoSlicerInterface):
    """Slices a decomposition into as many CDD layers as its size calls for, and orders
    the groups. Stateless but for its one setting; a deployment that wants other rules
    substitutes its own at the `AutoSlicerInterface` seam."""

    def __init__(self, *, max_children: int = Slicing.DEFAULT_MAX_CHILDREN) -> None:
        if max_children < 2:
            raise ValueError(
                f"max_children must be at least 2, got {max_children}: a group of one "
                "adds a layer and groups nothing"
            )
        self._max_children = max_children

    @property
    def max_children(self) -> int:
        return self._max_children

    def slice(self, items: Sequence[WorkItem]) -> SlicePlan:
        """Groups `items`, which must already be in dependency order, bottom-up."""
        level = [_Draft(SliceLayer.STORY, item.title, (item.item_id,), ()) for item in items]
        ordinals = {layer: 0 for layer in Slicing.LAYERS_OUTER_TO_INNER}
        layers: tuple[SliceLayer, ...] = Slicing._GROUP_LAYERS_INNER_TO_OUTER
        if any(item.epic for item in items):
            level = self._named_epics(items, level, ordinals)
            layers = layers[1:]
        for layer in layers:
            if len(level) <= self._max_children:
                break
            grouped: list[_Draft] = []
            for chunk in self._balanced(level):
                ordinals[layer] += 1
                ids = tuple(i for draft in chunk for i in draft.item_ids)
                title = f"{layer.value.title()} {ordinals[layer]}"
                if layer is SliceLayer.EPIC:
                    title = f"{title}: {chunk[0].title}"
                grouped.append(_Draft(layer, title, ids, chunk))
            level = grouped

        nodes: list[SliceNode] = []
        counters = {layer: 0 for layer in Slicing.LAYERS_OUTER_TO_INNER}
        for draft in level:
            self._flatten(draft, None, counters, nodes)
        return SlicePlan(tuple(nodes))

    def sequence(self, items: Sequence[WorkItem], plan: SlicePlan) -> tuple[WorkItem, ...]:
        """`items` with the ordering the slices prescribe: each group's entry stories also
        wait for the terminal stories of the group before it, so a group runs to completion
        before the next begins. Defined for a plan `plan.violations` accepts."""
        by_id = {item.item_id: item for item in items}
        extra: dict[str, list[str]] = defaultdict(list)
        siblings: dict[str | None, list[SliceNode]] = defaultdict(list)
        for node in plan.nodes:
            if node.layer is not SliceLayer.STORY:
                siblings[node.parent_id].append(node)
        for group in siblings.values():
            for previous, current in zip(group, group[1:], strict=False):
                waits_for = self._terminals(previous.item_ids, by_id)
                for entry in self._entries(current.item_ids, by_id):
                    extra[entry].extend(waits_for)
        return tuple(
            replace(item, depends_on=tuple(dict.fromkeys((*item.depends_on, *extra[item.item_id]))))
            if extra[item.item_id]
            else item
            for item in items
        )

    @staticmethod
    def _terminals(item_ids: Sequence[str], by_id: dict[str, WorkItem]) -> list[str]:
        """The items of a group that nothing else in the group waits for."""
        inside = set(item_ids)
        needed = {dep for i in item_ids for dep in by_id[i].depends_on if dep in inside}
        return [i for i in item_ids if i not in needed]

    @staticmethod
    def _entries(item_ids: Sequence[str], by_id: dict[str, WorkItem]) -> list[str]:
        """The items of a group that wait for nothing else in the group."""
        inside = set(item_ids)
        return [i for i in item_ids if not any(dep in inside for dep in by_id[i].depends_on)]

    def _named_epics(
        self,
        items: Sequence[WorkItem],
        stories: list[_Draft],
        ordinals: dict[SliceLayer, int],
    ) -> list[_Draft]:
        """Epics from the planner's own names: a run of consecutive items under one `epic` is
        one epic, split by size if it is over the cap, and a run with no name is an epic too,
        titled by its place. A name that returns after other work is a new epic of the same
        name -- a group is only ever a consecutive run, so the order stays sound."""
        runs: list[tuple[str, list[_Draft]]] = []
        for item, story in zip(items, stories, strict=True):
            if runs and runs[-1][0] == item.epic:
                runs[-1][1].append(story)
            else:
                runs.append((item.epic, [story]))
        epics: list[_Draft] = []
        for name, drafts in runs:
            parts = self._balanced(drafts) if len(drafts) > self._max_children else [tuple(drafts)]
            for number, part in enumerate(parts, start=1):
                ordinals[SliceLayer.EPIC] += 1
                if not name:
                    title = f"Epic {ordinals[SliceLayer.EPIC]}: {part[0].title}"
                elif len(parts) == 1:
                    title = name
                else:
                    title = f"{name} ({number}/{len(parts)})"
                ids = tuple(i for draft in part for i in draft.item_ids)
                epics.append(_Draft(SliceLayer.EPIC, title, ids, part))
        return epics

    def _balanced(self, level: list[_Draft]) -> list[tuple[_Draft, ...]]:
        """Consecutive chunks of at most `max_children`, as even as they can be: 9 under a
        cap of 8 is 5 and 4, never 8 and 1."""
        count = -(-len(level) // self._max_children)
        size, extra = divmod(len(level), count)
        chunks: list[tuple[_Draft, ...]] = []
        start = 0
        for index in range(count):
            end = start + size + (1 if index < extra else 0)
            chunks.append(tuple(level[start:end]))
            start = end
        return chunks

    def _flatten(
        self,
        draft: _Draft,
        parent_id: str | None,
        counters: dict[SliceLayer, int],
        out: list[SliceNode],
    ) -> None:
        counters[draft.layer] += 1
        if draft.layer is SliceLayer.STORY:
            slice_id = f"story-{draft.item_ids[0]}"
        else:
            slice_id = f"{draft.layer.value}-{counters[draft.layer]}"
        out.append(SliceNode(slice_id, draft.layer, draft.title, parent_id, draft.item_ids))
        for child in draft.children:
            self._flatten(child, slice_id, counters, out)
