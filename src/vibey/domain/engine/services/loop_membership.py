# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping, Sequence
from types import MappingProxyType

from vibey.domain.engine.models.candidate import Candidate
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.domain.engine.services.interfaces.loop_membership_interface import (
    LoopMembershipInterface,
)


class LoopMembership(LoopMembershipInterface):
    """Which loop an engine belongs to, derived from its tier. Stateless."""

    def loop_of(self, descriptor: EngineDescriptor) -> Loop:
        return Engine.LOOP_BY_TIER[descriptor.tier]

    def split(self, candidates: Sequence[Candidate]) -> Mapping[Loop, tuple[Candidate, ...]]:
        return MappingProxyType(
            {
                loop: tuple(c for c in candidates if Engine.LOOP_BY_TIER[c.tier] is loop)
                for loop in Loop
            }
        )

    def default_adapter(self, loop: Loop) -> EngineId:
        from vibey.domain.engine.services.engine_loop import EngineLoop

        return EngineLoop.DEFAULT_ADAPTER[loop]
