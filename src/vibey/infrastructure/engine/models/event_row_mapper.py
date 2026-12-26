# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping
from typing import Any

from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.models.ledger_event import LedgerEvent
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.models.provenance import Provenance
from vibey.domain.engine.models.unrecognized_engine_id import UnrecognizedEngineId
from vibey.domain.engine.models.unrecognized_phase import UnrecognizedPhase
from vibey.domain.engine.models.unrecognized_provenance import UnrecognizedProvenance
from vibey.domain.engine.services.engine import Engine
from vibey.domain.engine.services.interfaces.event_kind_parser_interface import (
    EventKindParserInterface,
)
from vibey.domain.engine.services.interfaces.stored_value_parser_interface import (
    StoredValueParserInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.phase_support import PhaseSupport


class EventRowMapper:
    """Turns one `event` row into a `LedgerEvent`.

    A class of its own so every reader of the table -- this repository, the
    appender, the search repository -- maps a row one way. Two copies of the
    mapping would drift the first time a column was added to one of them.

    Every closed vocabulary on the row is read forward-compatibly: `kind` since
    vibey#275, and `phase`, `engine_id` and `provenance` since vibey#287. A value a
    newer vibey wrote comes back as its stored text in an `Unrecognized*` type,
    never a `ValueError`. One row this version predates must not make a project's
    whole ledger unreadable to every older worker in a rolling upgrade -- and
    `engine_id` needs no migration to grow, so #281's `claudeloop-local` reaches
    this mapper the moment a newer worker runs it.
    """

    def __init__(
        self,
        kinds: EventKindParserInterface = Ledger.event_kind_parser(),
        *,
        phases: StoredValueParserInterface[Phase, UnrecognizedPhase] = PhaseSupport.PHASE_PARSER,
        engines: StoredValueParserInterface[
            EngineId, UnrecognizedEngineId
        ] = Engine.engine_id_parser(),
        provenances: StoredValueParserInterface[
            Provenance, UnrecognizedProvenance
        ] = Ledger.PROVENANCE_PARSER,
    ) -> None:
        self._kinds = kinds
        self._phases = phases
        self._engines = engines
        self._provenances = provenances

    def to_event(self, row: Mapping[str, Any]) -> LedgerEvent:
        engine_id = row["engine_id"]
        # asyncpg hands a jsonb column back as text, the ORM seam already decoded.
        payload = row["payload"]
        return LedgerEvent(
            event_id=row["event_id"],
            project_id=row["project_id"],
            cycle=row["cycle"],
            phase=self._phases.parse(row["phase"]),
            seq=row["seq"],
            kind=self._kinds.parse(row["kind"]),
            engine_id=self._engines.parse(engine_id) if engine_id is not None else None,
            job_id=row["job_id"],
            causation_id=row["causation_id"],
            correlation_id=row["correlation_id"],
            provenance=self._provenances.parse(row["provenance"]),
            produced_at=row["produced_at"],
            payload=json.loads(payload) if isinstance(payload, str) else dict(payload),
            digest=row["digest"],
        )
