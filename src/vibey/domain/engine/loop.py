# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The two loops as a vocabulary and a membership rule (ADR-0046 sections 1 and 2,
sub-doctrine 8.c).

The family runs exactly two loops, `sovereignloop` and `paidloop`. The vocabulary is
`vibey.domain.engine.engine.Loop`, and a loop's membership is derived from `EngineDescriptor.tier`
through `LOOP_BY_TIER` there -- it is never declared a second time, so there is only one
classification to keep true. This module adds what the vocabulary lacked: a forward-compatible
reader for a stored loop id, the sovereign-first preference between loops, each loop's default
adapter (8.b), and a split of rotation candidates by loop.

Pure: no I/O, no clock, no async.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import ClassVar, Final

from vibey.domain.engine.engine import (
    LOOP_BY_TIER,
    PAID_DEFAULT_ENGINE,
    EngineDescriptor,
    EngineId,
    Loop,
)
from vibey.domain.engine.interfaces.loop_interface import LoopMembershipInterface
from vibey.domain.engine.interfaces.stored_value_interface import StoredValueParserInterface
from vibey.domain.engine.rotation import Candidate
from vibey.domain.engine.stored_value import StoredValueParser, UnrecognizedValue

LoopId = Loop
"""ADR-0046 calls the loop vocabulary `LoopId`. It is `engine.Loop`, one enum, under the
name the ADR uses, so a later rename is mechanical and there is never a second vocabulary."""


@dataclass(frozen=True, slots=True)
class UnrecognizedLoopId(UnrecognizedValue):
    """A stored loop id this vibey has no `Loop` member for (vibey#287).

    A newer vibey that grew a third loop writes it into ledger events and run messages that
    reach the older workers of a rolling upgrade at once. An older worker never routes to
    such a loop; what it must not do is crash on the row.
    """

    members: ClassVar[frozenset[str]] = frozenset(loop.value for loop in Loop)


type StoredLoopId = Loop | UnrecognizedLoopId
"""What a stored loop id reads as: a member this vibey knows, or the text of one it does not.
Narrow with `isinstance(loop_id, Loop)` before using it as a key of a `Mapping[Loop, ...]`."""

LOOP_ID_PARSER: Final[StoredValueParserInterface[Loop, UnrecognizedLoopId]] = StoredValueParser(
    Loop, UnrecognizedLoopId
)
"""The parser every reader of a stored loop id shares. Stateless. `Loop` has no legacy
spellings, so it takes no aliases."""

LOOP_PREFERENCE: Final[tuple[Loop, ...]] = (Loop.SOVEREIGNLOOP, Loop.PAIDLOOP)
"""Which loop the outer rotation layer prefers (8.a, 8.c): the sovereign one, always."""

DEFAULT_ADAPTER: Final[Mapping[Loop, EngineId]] = MappingProxyType(
    {Loop.SOVEREIGNLOOP: EngineId.GPTOSSLOOP, Loop.PAIDLOOP: PAID_DEFAULT_ENGINE}
)
"""Each loop's default adapter (8.b): gptossloop is the sovereign default engine, claudeloop
the paid one."""


class LoopMembership:
    """Which loop an engine belongs to, derived from its tier. Stateless."""

    def loop_of(self, descriptor: EngineDescriptor) -> Loop:
        return LOOP_BY_TIER[descriptor.tier]

    def split(self, candidates: Sequence[Candidate]) -> Mapping[Loop, tuple[Candidate, ...]]:
        return MappingProxyType(
            {loop: tuple(c for c in candidates if LOOP_BY_TIER[c.tier] is loop) for loop in Loop}
        )

    def default_adapter(self, loop: Loop) -> EngineId:
        return DEFAULT_ADAPTER[loop]


LOOP_MEMBERSHIP: Final[LoopMembershipInterface] = LoopMembership()
"""Stateless, so one instance serves. Annotated with the interface so `mypy --strict`
checks the class against its seam."""
