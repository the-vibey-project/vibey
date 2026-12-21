# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from vibey.domain.engine.models.slice_layer import SliceLayer
from vibey.domain.engine.models.slice_node import SliceNode
from vibey.domain.engine.services.interfaces.slice_plan_interface import SlicePlanInterface


@dataclass(frozen=True, slots=True)
class SlicePlan(SlicePlanInterface):
    """Every slice of one decomposition, outermost first and in execution order."""

    nodes: tuple[SliceNode, ...]

    def layers_used(self) -> tuple[SliceLayer, ...]:
        from vibey.domain.engine.services.slicing import Slicing

        used = {node.layer for node in self.nodes}
        return tuple(layer for layer in Slicing.LAYERS_OUTER_TO_INNER if layer in used)

    def path_of(self, item_id: str) -> tuple[str, ...]:
        """The slice ids from the outermost group down to the item's story; empty if none."""
        by_id = {node.slice_id: node for node in self.nodes}
        story = next(
            (n for n in self.nodes if n.layer is SliceLayer.STORY and item_id in n.item_ids), None
        )
        path: list[str] = []
        node = story
        while node is not None:
            path.append(node.slice_id)
            node = by_id.get(node.parent_id) if node.parent_id is not None else None
        return tuple(reversed(path))

    def titles_of(self, item_id: str) -> tuple[str, ...]:
        """The titles along `path_of`, so a job can say which feature set it serves."""
        by_id = {node.slice_id: node for node in self.nodes}
        return tuple(by_id[slice_id].title for slice_id in self.path_of(item_id))

    def violations(self, item_ids: Sequence[str]) -> tuple[str, ...]:
        """Every way the slicing is unsound for `item_ids`; empty means it can be used."""
        from vibey.domain.engine.services.slicing import Slicing

        violations: list[str] = []
        ids = [node.slice_id for node in self.nodes]
        for slice_id in sorted({i for i in ids if ids.count(i) > 1}):
            violations.append(f"duplicate slice id {slice_id!r}")

        by_id = {node.slice_id: node for node in self.nodes}
        for node in self.nodes:
            if node.parent_id is None:
                continue
            parent = by_id.get(node.parent_id)
            if parent is None:
                violations.append(f"slice {node.slice_id!r} has unknown parent {node.parent_id!r}")
            elif Slicing._DEPTH[parent.layer] >= Slicing._DEPTH[node.layer]:
                violations.append(
                    f"slice {node.slice_id!r} ({node.layer}) has parent {parent.slice_id!r} "
                    f"({parent.layer}), which is not on an outer layer"
                )

        violations.extend(self._story_violations(item_ids))
        violations.extend(self._group_violations())
        return tuple(violations)

    def _story_violations(self, item_ids: Sequence[str]) -> list[str]:
        violations: list[str] = []
        stories = [node for node in self.nodes if node.layer is SliceLayer.STORY]
        placed: dict[str, int] = defaultdict(int)
        for story in stories:
            if len(story.item_ids) != 1:
                violations.append(f"story {story.slice_id!r} must hold exactly one item")
            for item_id in story.item_ids:
                placed[item_id] += 1
        known = set(item_ids)
        for item_id in item_ids:
            if placed[item_id] == 0:
                violations.append(f"item {item_id!r} is in no story")
        for item_id, count in sorted(placed.items()):
            if count > 1:
                violations.append(f"item {item_id!r} is in more than one story")
            if item_id not in known:
                violations.append(f"story holds unknown item {item_id!r}")
        return violations

    def _group_violations(self) -> list[str]:
        children: dict[str, list[SliceNode]] = defaultdict(list)
        for node in self.nodes:
            if node.parent_id is not None:
                children[node.parent_id].append(node)
        return [
            f"{node.layer} {node.slice_id!r} does not hold the stories beneath it"
            for node in self.nodes
            if node.layer is not SliceLayer.STORY
            and node.item_ids != tuple(i for c in children[node.slice_id] for i in c.item_ids)
        ]
