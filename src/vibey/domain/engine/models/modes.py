# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from vibey.domain.engine.models.acp_mode import AcpMode
from vibey.domain.engine.models.hub_scope import HubScope


class Modes:
    """The two ACP session modes and the hub scopes each one may use (SP-ACP).

    `observe` reads; `drive` reads, answers a gate that does not spend, and starts, pauses or
    unwinds work. Neither ever holds `spend`: the mode table has no such entry, and the result
    is intersected with the scopes the hub grants the agent principal (`[hub] agent_scopes`), so
    a mode can narrow what the hub allows and never widen it.

    A tool may be read differently by a mode than by the hub (ADR-0102): `vibey_search` needs the
    hub's `web` scope, but to a session it is a read, so observe may run it; `vibey_fetch` needs
    `web` in the session's mode itself, and no mode holds `web`, so no ACP session fetches. Neither
    is a `/` command today (the chat is typed by a person, who has a browser), so this is the rule
    `admits` keeps for when one is. Declared by `interfaces/modes_interface.py`.
    """

    OBSERVE: Final = "observe"

    DRIVE: Final = "drive"

    MODE_CATALOGUE: Final[Mapping[str, AcpMode]] = {
        OBSERVE: AcpMode(
            OBSERVE,
            "Observe",
            "Read projects, gates and the ledger. Never answers or starts anything.",
        ),
        DRIVE: AcpMode(
            DRIVE,
            "Drive",
            "Read, answer non-spending gates, and start, pause or unwind work.",
        ),
    }

    MODE_SCOPES: Final[Mapping[str, frozenset[HubScope]]] = {
        OBSERVE: frozenset({HubScope.VIEW}),
        DRIVE: frozenset({HubScope.VIEW, HubScope.ANSWER, HubScope.RUN}),
    }

    """What each mode may use at most. `SPEND` is in neither, and a test holds it so."""
