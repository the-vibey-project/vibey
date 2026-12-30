# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.unrecognized_loop_id import UnrecognizedLoopId
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.engine_loop_interface import EngineLoopInterface
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)
from vibey.domain.engine.services.stored_value_parser import StoredValueParser

if TYPE_CHECKING:
    from vibey.domain.engine.services.loop_membership import LoopMembership

type StoredLoopId = Loop | UnrecognizedLoopId


class EngineLoop(EngineLoopInterface):
    """The two loops as a vocabulary and a membership rule (ADR-0046 sections 1 and 2,
    sub-doctrine 8.c).

    The family runs exactly two loops, `sovereignloop` and `paidloop`. The vocabulary is
    `vibey.domain.engine.models.loop.Loop`, and a loop's membership is derived from `EngineDescriptor.tier`
    through `LOOP_BY_TIER` there -- it is never declared a second time, so there is only one
    classification to keep true. This module adds what the vocabulary lacked: a forward-compatible
    reader for a stored loop id, the sovereign-first preference between loops, each loop's default
    adapter (8.b), and a split of rotation candidates by loop.

    Pure: no I/O, no clock, no async.
    """

    LoopId = Loop

    """ADR-0046 calls the loop vocabulary `LoopId`. It is `engine.Loop`, one enum, under the
name the ADR uses, so a later rename is mechanical and there is never a second vocabulary."""

    """What a stored loop id reads as: a member this vibey knows, or the text of one it does not.
Narrow with `isinstance(loop_id, Loop)` before using it as a key of a `Mapping[Loop, ...]`."""

    LOOP_ID_PARSER: Final[StoredValueParserInterface[Loop, UnrecognizedLoopId]] = StoredValueParser(
        Loop, UnrecognizedLoopId
    )

    """The parser every reader of a stored loop id shares. Stateless. `Loop` has no legacy
spellings, so it takes no aliases."""

    LOOP_PREFERENCE: Final[tuple[Loop, ...]] = (Loop.PAIDLOOP, Loop.SOVEREIGNLOOP)

    """Which loop the outer rotation layer prefers (8.c, ADR-0143): the paid one, which the
    sovereign loop backs when the operator named it or a failover declared it."""

    DEFAULT_ADAPTER: Final[Mapping[Loop, EngineId]] = MappingProxyType(
        {Loop.SOVEREIGNLOOP: EngineId.GPTOSSLOOP, Loop.PAIDLOOP: Engine.paid_default_engine()}
    )

    """Each loop's default adapter (8.b): gptossloop is the sovereign default engine, claudeloop
the paid one."""

    @classmethod
    @functools.cache
    def loop_membership(cls) -> LoopMembership:
        from vibey.domain.engine.services.loop_membership import LoopMembership

        return LoopMembership()

    """Stateless, so one instance serves. Annotated with the interface so `mypy --strict`
checks the class against its seam."""
