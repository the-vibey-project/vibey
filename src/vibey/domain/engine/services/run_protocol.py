# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from datetime import datetime
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.services.interfaces.run_protocol_interface import RunProtocolInterface

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.route_request import RouteRequest
    from vibey.domain.engine.contracts.run_request import RunRequest
    from vibey.domain.engine.models.run_accepted import RunAccepted
    from vibey.domain.engine.models.run_result import RunResult
    from vibey.domain.engine.models.run_routed import RunRouted
    from vibey.domain.engine.services.run_queue_names import RunQueueNames

type RunMessage = (
    RouteRequest | RunRouted | RunRequest | RunAccepted | RunProgress | RunResult | RunControl
)


class RunProtocol(RunProtocolInterface):
    """The two-loop run protocol: the messages that cross a process boundary, and the queue
    names they travel on (ADR-0046 §3).

    No message carries a completion claim or a capacity field (non-negotiables 2 and 3): a
    capacity rejection is the loop's own refusal, never a field a caller can read as capacity.
    Every datetime is timezone-aware. The module has no clock, no I/O and no async; the codec
    and the argument policy are sibling modules.

    The loop a message names is `vibey.domain.engine.models.loop.Loop`, whose values (`sovereignloop`,
    `paidloop`) are the wire spelling ADR-0046 gives.
    """

    SCHEMA_ROUTE: Final = "vibey.run.route/1"

    SCHEMA_ROUTED: Final = "vibey.run.routed/1"

    SCHEMA_REQUEST: Final = "vibey.run.request/1"

    SCHEMA_ACCEPTED: Final = "vibey.run.accepted/1"

    SCHEMA_PROGRESS: Final = "vibey.run.progress/1"

    SCHEMA_RESULT: Final = "vibey.run.result/1"

    SCHEMA_CONTROL: Final = "vibey.run.control/1"

    @staticmethod
    def _require_aware(owner: str, **values: datetime | None) -> None:
        for name, value in values.items():
            if value is not None and value.utcoffset() is None:
                raise ValueError(f"{owner}.{name} must be timezone-aware")

    _SEAT: Final = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)?$")

    @classmethod
    @functools.cache
    def run_queue_names(cls) -> RunQueueNames:
        from vibey.domain.engine.services.run_queue_names import RunQueueNames

        return RunQueueNames()

    """The default names (`[bus] prefix` = `vibey`). Annotated with the interface so
`mypy --strict` checks the class against its seam."""
