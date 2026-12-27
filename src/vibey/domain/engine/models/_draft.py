# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.slice_layer import SliceLayer


@dataclass(frozen=True, slots=True)
class _Draft:
    """A slice before its parent is known."""

    layer: SliceLayer
    title: str
    item_ids: tuple[str, ...]
    children: tuple["_Draft", ...]
