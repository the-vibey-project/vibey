# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.slice_layer import SliceLayer


@dataclass(frozen=True, slots=True)
class SliceNode:
    """One slice: where it sits, and the work items beneath it in execution order."""

    slice_id: str
    layer: SliceLayer
    title: str
    parent_id: str | None
    item_ids: tuple[str, ...]
