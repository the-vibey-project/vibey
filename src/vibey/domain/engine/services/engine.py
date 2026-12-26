# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.engine_tier import EngineTier
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.plugin_system import PluginSystem
from vibey.domain.engine.services.interfaces.engine_interface import EngineInterface
from vibey.domain.engine.services.stored_value_parser import StoredValueParser

if TYPE_CHECKING:
    from vibey.domain.engine.models.engine_id import EngineId
    from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId

type StoredEngineId = EngineId | UnrecognizedEngineId


class Engine(EngineInterface):
    """The module-level members that lived in `vibey.domain.engine.services.engine`."""

    EXIT_CODE_WIND_DOWN = 75

    EXIT_CODE_BACKEND_MISCONFIGURED = 78

    RETIRED_ENGINES: Final[Mapping[str, str]] = MappingProxyType(
        {
            "cursorloop": (
                " -- cursorloop was retired by ADR-0078 (#1376) and deleted with its runner; "
                "claudeloop and codexloop are the paid engines"
            ),
            "agyloop": (
                " -- agyloop was retired by ADR-0078 (#1376) and deleted with its runner; "
                "claudeloop and codexloop are the paid engines"
            ),
        }
    )

    """Engine ids the family once shipped and has since deleted, each with the clause a refusal
appends to say so. A configuration, flag or allow-list that still names one is refused out
loud, naming the decision -- never read as a typo and never dropped quietly (12.e). A stored
row that names one stays valid history and reads as an `UnrecognizedEngineId`."""

    TIER_PREFERENCE: tuple[EngineTier, ...] = (EngineTier.LOCAL, EngineTier.PAID)

    LOOP_BY_TIER: Final[Mapping[EngineTier, Loop]] = MappingProxyType(
        {EngineTier.LOCAL: Loop.SOVEREIGNLOOP, EngineTier.PAID: Loop.PAIDLOOP}
    )

    """The loop that drives an engine of each tier (8.c): the sovereign loop what runs on the
operator's own hardware, the paid loop every paid engine."""

    DEFAULT_LOOP: Final = Loop.PAIDLOOP

    """The default loop: the Claude Code CLI (claudeloop), by the operator's direction; every other loop is reached only by declaration. This
states the rule. The selector does not read a paid declaration yet: it prefers the local tier
(`TIER_PREFERENCE`) and falls back to a paid engine whenever no local engine is eligible."""

    @classmethod
    @functools.cache
    def paid_default_engine(cls) -> EngineId:
        from vibey.domain.engine.models.engine_id import EngineId

        return EngineId.CLAUDELOOP

    """The canon's paid default (8.b): Claude, through claudeloop, the paid engine a paid
declaration reaches unless it names another. It never makes paid a default over sovereign.
The selector does not act on it yet: within the paid tier it rotates by weight."""

    @classmethod
    def expand_loop_keywords(cls, names: Iterable[str]) -> tuple[str, ...]:
        """`names` with the loop keyword `paidloop` read as the paid default's engine id.

        `paidloop` written where an engine id goes declares paidloop with its default
        adapter alone; another paid adapter joins only when it is named. `sovereignloop`
        is not a keyword. Order is kept and a repeat dropped; every other name passes
        through untouched, for the caller to judge.
        """
        expanded: list[str] = []
        for name in names:
            if name == Loop.PAIDLOOP.value:
                name = cls.paid_default_engine().value
            if name not in expanded:
                expanded.append(name)
        return tuple(expanded)

    REPEALED_FROM_LOOPS: Final[frozenset[EngineId]] = frozenset()

    """Engines 8.b repeals from both loops while their code is still in the tree. Their
descriptors are not changed by being named here: anything that reports one reports it as
the code says, and says the canon differs. Empty since the repealed OpenCode engine and its
runner were deleted: a repeal ends in deletion, and this set holds only the interval between
the two."""

    @classmethod
    @functools.cache
    def renamed_engines(cls) -> MappingProxyType[EngineId, str]:
        from vibey.domain.engine.models.engine_id import EngineId

        return MappingProxyType(
            {
                EngineId.QWENLOOP: (
                    "since ADR-0064 qwenloop runs a Qwen model (qwen3:14b unless QWENLOOP_MODEL "
                    "names another); the gpt-oss engine it used to be is gptossloop"
                ),
            }
        )

    """Engines whose name now means something it did not, and what a reader who knew the old
meaning needs to hear. Reported beside the engine; nothing selects by it."""

    _PLUGIN_GRANTS: Final = frozenset({PluginSystem.CLAUDE_PLUGINS, PluginSystem.VIBEY_BUNDLE})

    """The plugin systems that grant a lane plugins: Claude's own, or vibey's bundle. A context
packet in the plan (`SKILLS_CONTEXT`) does not."""

    """What a stored engine id reads as: a member this vibey knows, or the text of one
it does not. Narrow with `isinstance(engine_id, EngineId)` before using it as a key
of a `Mapping[EngineId, ...]` or handing it to anything that runs an engine."""

    @classmethod
    @functools.cache
    def engine_id_parser(cls) -> StoredValueParser[EngineId, UnrecognizedEngineId]:
        from vibey.domain.engine.models.engine_id import EngineId
        from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId

        return StoredValueParser(EngineId, UnrecognizedEngineId)

    """The parser every reader of an `engine_id` column shares. Stateless."""
