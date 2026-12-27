# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.slice_layer import SliceLayer
from vibey.domain.engine.services.interfaces.slicing_interface import SlicingInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.auto_slicer import AutoSlicer


class Slicing(SlicingInterface):
    """Multi-layer slicing of a BUILD decomposition (ADR-0092, issue #1666).

    A large task is not one flat list of work items. Convergence-Driven Development
    (ADR-0039) measures delivery at four nested scopes, outermost first: the project
    vision, the phase or milestone, the feature set or epic, and the feature, unit or
    user story. This module lays those scopes over the work-item graph a producer
    returned, and turns each boundary between sibling groups into an ordering the
    queue enforces.

    The work item is the story: the one thing an engine builds. Everything above it is
    a grouping the slicer adds, and only as many layers as the plan's size needs. A
    plan that fits one group stays stories; one that does not gains epics; and so on up
    through phases and the project, never past the four. Every plan therefore sits on
    at least one layer, and the slicing is finished -- the whole sliced plan exists --
    before any of it is enqueued, because the handler enqueues it in one transaction.

    Groups are consecutive runs of a plan already in dependency order, so a group never
    depends on a later one and the order that results is acyclic by construction.
    """

    DEFAULT_MAX_CHILDREN: Final = 8

    """The most children one group holds before the plan gains the next layer out."""

    LAYERS_OUTER_TO_INNER: Final = (
        SliceLayer.PROJECT,
        SliceLayer.PHASE,
        SliceLayer.EPIC,
        SliceLayer.STORY,
    )

    _GROUP_LAYERS_INNER_TO_OUTER: Final = (SliceLayer.EPIC, SliceLayer.PHASE, SliceLayer.PROJECT)

    _DEPTH: Final = {layer: depth for depth, layer in enumerate(LAYERS_OUTER_TO_INNER)}

    @classmethod
    @functools.cache
    def auto_slicer(cls) -> AutoSlicer:
        from vibey.domain.engine.services.auto_slicer import AutoSlicer

        return AutoSlicer()
