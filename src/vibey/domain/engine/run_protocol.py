# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The two-loop run protocol: the messages that cross a process boundary, and the queue
names they travel on (ADR-0046 §3).

No message carries a completion claim or a capacity field (non-negotiables 2 and 3): a
capacity rejection is the loop's own refusal, never a field a caller can read as capacity.
Every datetime is timezone-aware. The module has no clock, no I/O and no async; the codec
and the argument policy are sibling modules.

The loop a message names is `vibey.domain.engine.engine.Loop`, whose values (`sovereignloop`,
`paidloop`) are the wire spelling ADR-0046 gives.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final
from uuid import UUID

from vibey.domain.engine.engine import Loop
from vibey.domain.engine.interfaces.run_protocol_interface import RunQueueNamesInterface
from vibey.domain.engine.residency import RESERVED_SEATS

SCHEMA_ROUTE: Final = "vibey.run.route/1"
SCHEMA_ROUTED: Final = "vibey.run.routed/1"
SCHEMA_REQUEST: Final = "vibey.run.request/1"
SCHEMA_ACCEPTED: Final = "vibey.run.accepted/1"
SCHEMA_PROGRESS: Final = "vibey.run.progress/1"
SCHEMA_RESULT: Final = "vibey.run.result/1"
SCHEMA_CONTROL: Final = "vibey.run.control/1"


class RunPurpose(StrEnum):
    RUN = "run"
    PROBE = "probe"


class RunStatus(StrEnum):
    EXITED = "exited"
    SUPERSEDED = "superseded"
    ABANDONED = "abandoned"
    REJECTED = "rejected"
    DEAD_LETTERED = "dead_lettered"
    DEADLINE_EXCEEDED = "deadline_exceeded"
    UNROUTABLE = "unroutable"


class RouteStatus(StrEnum):
    ROUTED = "routed"
    UNROUTABLE = "unroutable"
    DEAD_LETTERED = "dead_lettered"


class RunControlCommand(StrEnum):
    STOP = "stop"
    WIND_DOWN = "wind_down"
    PROMPT_NOW = "prompt-now"
    PROMPT_AT_BREAK = "prompt-at-break"
    SUPERSEDE = "supersede"


def _require_aware(owner: str, **values: datetime | None) -> None:
    for name, value in values.items():
        if value is not None and value.utcoffset() is None:
            raise ValueError(f"{owner}.{name} must be timezone-aware")


@dataclass(frozen=True, slots=True)
class RunSupersede:
    key: str
    attempt: int

    def __post_init__(self) -> None:
        if not self.key:
            raise ValueError("RunSupersede.key must not be empty")
        if self.attempt < 0:
            raise ValueError(f"RunSupersede.attempt must be at least 0, got {self.attempt}")


@dataclass(frozen=True, slots=True)
class RouteCandidate:
    engine_id: str
    weight: int

    def __post_init__(self) -> None:
        if not self.engine_id:
            raise ValueError("RouteCandidate.engine_id must not be empty")
        if self.weight < 0:
            raise ValueError(f"RouteCandidate.weight must be at least 0, got {self.weight}")


@dataclass(frozen=True, slots=True)
class RouteRequest:
    route_id: UUID
    loop_id: Loop
    project_id: UUID | None
    candidates: tuple[RouteCandidate, ...]
    pin: str | None
    model_pin: str | None
    min_context: int | None
    requested_at: datetime
    caller: str

    def __post_init__(self) -> None:
        seen: set[str] = set()
        for candidate in self.candidates:
            if candidate.engine_id in seen:
                raise ValueError(f"RouteRequest.candidates repeats engine {candidate.engine_id}")
            seen.add(candidate.engine_id)
        if self.min_context is not None and self.min_context < 1:
            raise ValueError(f"RouteRequest.min_context must be at least 1, got {self.min_context}")
        _require_aware("RouteRequest", requested_at=self.requested_at)
        if not self.caller:
            raise ValueError("RouteRequest.caller must not be empty")


@dataclass(frozen=True, slots=True)
class RunRouted:
    route_id: UUID
    loop_id: Loop
    status: RouteStatus
    engine_id: str | None
    seat: str | None
    model: str | None
    switched: bool
    reason: str
    routed_at: datetime
    route_ms: float
    seat_depth: int | None
    seat_oldest_wait_seconds: float | None

    def __post_init__(self) -> None:
        named = self.engine_id is not None and self.seat is not None
        if named != (self.status is RouteStatus.ROUTED):
            raise ValueError(
                "RunRouted.engine_id and RunRouted.seat are both set exactly when status is "
                f"routed (status={self.status}, engine_id={self.engine_id!r}, seat={self.seat!r})"
            )
        _require_aware("RunRouted", routed_at=self.routed_at)
        if self.route_ms < 0:
            raise ValueError(f"RunRouted.route_ms must be at least 0, got {self.route_ms}")


@dataclass(frozen=True, slots=True)
class RunRequest:
    run_id: UUID
    loop_id: Loop
    engine_id: str
    route_id: UUID | None
    model_pin: str | None
    purpose: RunPurpose
    args: tuple[str, ...]
    cwd: str
    run_dir: str | None
    supersedes: RunSupersede | None
    deadline_seconds: int
    start_by: datetime
    capture_output: bool
    requested_at: datetime
    caller: str

    def __post_init__(self) -> None:
        if not self.cwd.startswith("/"):
            raise ValueError(f"RunRequest.cwd must be absolute, got {self.cwd!r}")
        if self.deadline_seconds < 1:
            raise ValueError(
                f"RunRequest.deadline_seconds must be at least 1, got {self.deadline_seconds}"
            )
        _require_aware("RunRequest", start_by=self.start_by, requested_at=self.requested_at)


@dataclass(frozen=True, slots=True)
class RunAccepted:
    run_id: UUID
    loop_id: Loop
    engine_id: str
    seat: str
    model: str | None
    instance: str
    pid: int | None
    started_at: datetime
    queued_seconds: float

    def __post_init__(self) -> None:
        _require_aware("RunAccepted", started_at=self.started_at)
        if self.queued_seconds < 0:
            raise ValueError(
                f"RunAccepted.queued_seconds must be at least 0, got {self.queued_seconds}"
            )


@dataclass(frozen=True, slots=True)
class RunProgress:
    run_id: UUID
    seq: int
    line: str

    def __post_init__(self) -> None:
        if self.seq < 1:
            raise ValueError(f"RunProgress.seq must be at least 1, got {self.seq}")


@dataclass(frozen=True, slots=True)
class RunResult:
    """What a run came to. It carries no completion, success or capacity field: an exit is
    reported as an exit, and whether the work is done is a claim only evidence can make."""

    run_id: UUID
    status: RunStatus
    exit_code: int | None
    meta_status: str | None
    started_at: datetime | None
    finished_at: datetime
    detail: str
    stdout: str | None
    stderr: str | None
    cached_at: datetime | None

    def __post_init__(self) -> None:
        _require_aware(
            "RunResult",
            started_at=self.started_at,
            finished_at=self.finished_at,
            cached_at=self.cached_at,
        )


@dataclass(frozen=True, slots=True)
class RunControl:
    run_id: UUID | None
    command: RunControlCommand
    text: str | None
    supersedes: RunSupersede | None

    def __post_init__(self) -> None:
        if self.command is RunControlCommand.SUPERSEDE:
            if self.supersedes is None or self.run_id is not None:
                raise ValueError(
                    "RunControl.supersedes is required and RunControl.run_id must be None "
                    "for supersede"
                )
            return
        if self.run_id is None or self.supersedes is not None:
            raise ValueError(
                "RunControl.run_id is required and RunControl.supersedes must be None "
                f"for {self.command}"
            )
        prompts = (RunControlCommand.PROMPT_NOW, RunControlCommand.PROMPT_AT_BREAK)
        if self.command in prompts and not self.text:
            raise ValueError(f"RunControl.text must not be empty for {self.command}")


type RunMessage = (
    RouteRequest | RunRouted | RunRequest | RunAccepted | RunProgress | RunResult | RunControl
)

_SEAT: Final = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)?$")


class RunQueueNames:
    """The exchanges, queues and routing keys of ADR-0046 §3, under one `[bus] prefix`."""

    def __init__(self, prefix: str = "vibey") -> None:
        self._prefix = prefix

    @property
    def prefix(self) -> str:
        return self._prefix

    def runs_exchange(self) -> str:
        return f"{self._prefix}.runs"

    def dead_exchange(self) -> str:
        return f"{self._prefix}.runs.dlx"

    def control_exchange(self) -> str:
        return f"{self._prefix}.runs.control"

    def intake_queue(self, loop: Loop) -> str:
        return f"{self._prefix}.runs.{loop}"

    def intake_key(self, loop: Loop) -> str:
        return str(loop)

    def seat_queue(self, loop: Loop, seat: str) -> str:
        return f"{self._prefix}.runs.{loop}.{self._seat(seat)}"

    def seat_key(self, loop: Loop, seat: str) -> str:
        return f"{loop}.{self._seat(seat)}"

    def probe_queue(self, loop: Loop) -> str:
        return f"{self._prefix}.runs.{loop}.probe"

    def probe_key(self, loop: Loop) -> str:
        return f"{loop}.probe"

    def intake_dead_queue(self, loop: Loop) -> str:
        return f"{self._prefix}.runs.{loop}.dead"

    def seat_dead_queue(self, loop: Loop, seat: str) -> str:
        return f"{self._prefix}.runs.{loop}.{self._seat(seat)}.dead"

    def control_keys(self, loop: Loop) -> tuple[str, str]:
        return (str(loop), "all")

    def queue_arguments(
        self, *, dead_key: str, delivery_limit: int, consumer_timeout_seconds: int
    ) -> dict[str, object]:
        return {
            "x-queue-type": "quorum",
            "x-delivery-limit": delivery_limit,
            "x-dead-letter-exchange": self.dead_exchange(),
            "x-dead-letter-routing-key": dead_key,
            "x-dead-letter-strategy": "at-least-once",
            "x-overflow": "reject-publish",
            "x-consumer-timeout": consumer_timeout_seconds * 1000,
        }

    @staticmethod
    def _seat(seat: str) -> str:
        if not _SEAT.fullmatch(seat):
            raise ValueError(
                f"seat {seat!r} is not a seat name: lower-case letters, digits and '-', "
                "with at most one '.'"
            )
        if seat in RESERVED_SEATS:
            raise ValueError(f"seat {seat!r} is reserved")
        return seat


RUN_QUEUE_NAMES: Final[RunQueueNamesInterface] = RunQueueNames()
"""The default names (`[bus] prefix` = `vibey`). Annotated with the interface so
`mypy --strict` checks the class against its seam."""
