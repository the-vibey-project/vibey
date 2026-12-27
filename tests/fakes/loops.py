# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory fakes for the loop service's seams (ADR-0046)."""

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from uuid import UUID

from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.loop_instance_refused import LoopInstanceRefused
from vibey.domain.engine.models.loop_measurement import LoopMeasurement
from vibey.domain.engine.models.residency_bounds import ResidencyBounds
from vibey.domain.engine.models.route_status import RouteStatus
from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.seat_cursor import SeatCursor
from vibey.infrastructure.bootstrap.models.amqp_not_connected import AmqpNotConnected
from vibey.infrastructure.bootstrap.services.in_memory_amqp_client import InMemoryAmqpClient
from vibey.infrastructure.engine.models.fence_decision import FenceDecision
from vibey.infrastructure.engine.models.fence_holder import FenceHolder
from vibey.infrastructure.engine.models.fence_outcome import FenceOutcome


class InMemoryRunResultStore:
    """RunResultStoreInterface in memory, keyed by (cwd, run_id). `fail_with` makes every
    write raise it, to prove a result is persisted before it is published and acked."""

    def __init__(self, *, fail_with: Exception | None = None) -> None:
        self.results: dict[tuple[str, UUID], RunResult] = {}
        self.writes: list[tuple[str, RunResult]] = []
        self.fail_with = fail_with

    def path(self, cwd: str, run_id: UUID) -> Path:
        return Path(cwd) / ".vibey" / "diagnostics" / f"{run_id}.result.json"

    def write(self, cwd: str, result: RunResult) -> None:
        if self.fail_with is not None:
            raise self.fail_with
        self.writes.append((cwd, result))
        self.results[(cwd, result.run_id)] = result

    def read(self, cwd: str, run_id: UUID) -> RunResult | None:
        return self.results.get((cwd, run_id))


class InMemoryLoopMeasurementLog:
    """LoopMeasurementLogInterface in memory: every measurement, in order."""

    def __init__(self, path: Path = Path("measurements.jsonl")) -> None:
        self._path = path
        self.records: list[LoopMeasurement] = []

    @property
    def path(self) -> Path:
        return self._path

    def record(self, measurement: LoopMeasurement) -> None:
        self.records.append(measurement)


class InMemoryRouteStore:
    """RouteStoreInterface in memory: the first route stored for an id wins."""

    def __init__(self) -> None:
        self.routes: dict[UUID, RunRouted] = {}
        self.created: list[UUID] = []

    def create_once(self, routed: RunRouted) -> RunRouted:
        if routed.route_id in self.routes:
            return self.routes[routed.route_id]
        self.routes[routed.route_id] = routed
        self.created.append(routed.route_id)
        return routed

    def get(self, route_id: UUID) -> RunRouted | None:
        return self.routes.get(route_id)

    def prune(self, older_than: datetime) -> int:
        old = [key for key, routed in self.routes.items() if routed.routed_at < older_than]
        for key in old:
            del self.routes[key]
        return len(old)


class InMemoryLoopCursorStore:
    """LoopCursorStoreInterface in memory; `saves` records every save, in order."""

    def __init__(self) -> None:
        self.cursors: dict[UUID | None, tuple[SeatCursor, ...]] = {}
        self.saves: list[tuple[UUID | None, tuple[SeatCursor, ...]]] = []

    def load(self, project_id: UUID | None) -> tuple[SeatCursor, ...]:
        return self.cursors.get(project_id, ())

    def save(self, project_id: UUID | None, cursors: Sequence[SeatCursor]) -> None:
        self.cursors[project_id] = tuple(cursors)
        self.saves.append((project_id, tuple(cursors)))


class FakeLocalRun:
    """LocalRunInterface whose end the test scripts: it has exited at start unless `hang`;
    `finish(code)` ends a hanging run; `stop` ends it with `stop_exit_code`."""

    def __init__(
        self,
        request: RunRequest,
        *,
        pid: int = 4242,
        exit_code: int = 0,
        stdout: str | None = None,
        stderr: str | None = None,
        meta_status: str | None = None,
        hang: bool = False,
        stop_exit_code: int = -9,
    ) -> None:
        self.request = request
        self._pid = pid
        self.exit_code: int | None = None
        self.stdout = stdout
        self.stderr = stderr
        self._meta_status = meta_status
        self.stop_exit_code = stop_exit_code
        self.stops: list[float] = []
        self.releases = 0
        self.controls: list[tuple[RunControlCommand, str | None]] = []
        self._finished = asyncio.Event()
        if not hang:
            self.finish(exit_code)

    @property
    def pid(self) -> int:
        return self._pid

    @property
    def run_dir(self) -> Path | None:
        if self.request.run_dir is None:
            return None
        return Path(self.request.cwd) / self.request.run_dir

    def finish(self, exit_code: int) -> None:
        if not self._finished.is_set():
            self.exit_code = exit_code
            self._finished.set()

    async def wait(self, timeout: float | None) -> int | None:
        try:
            await asyncio.wait_for(self._finished.wait(), timeout)
        except TimeoutError:
            return None
        return self.exit_code

    async def stop(self, grace_seconds: float) -> None:
        self.stops.append(grace_seconds)
        self.finish(self.stop_exit_code)

    async def release(self) -> None:
        self.releases += 1

    def control(self, command: RunControlCommand, text: str | None) -> bool:
        self.controls.append((command, text))
        return self.request.run_dir is not None

    def output(self) -> tuple[str | None, str | None]:
        return (self.stdout, self.stderr)

    def meta_status(self) -> str | None:
        return self._meta_status


class FakeLocalRunExecutor:
    """LocalRunExecutorInterface in memory. Every start builds a FakeLocalRun from the
    scripted values (change them between starts); `reject` and `start_error` script refusals."""

    def __init__(
        self,
        *,
        reject: str | None = None,
        start_error: Exception | None = None,
        exit_code: int = 0,
        stdout: str | None = None,
        stderr: str | None = None,
        meta_status: str | None = None,
        hang: bool = False,
    ) -> None:
        self.reject = reject
        self.start_error = start_error
        self.exit_code = exit_code
        self.stdout = stdout
        self.stderr = stderr
        self.meta_status = meta_status
        self.hang = hang
        self.checked: list[UUID] = []
        self.starts: list[tuple[RunRequest, dict[str, str]]] = []
        self.runs: list[FakeLocalRun] = []

    def reason_to_reject(self, request: RunRequest) -> str | None:
        self.checked.append(request.run_id)
        return self.reject

    async def start(self, request: RunRequest, *, env_overlay: Mapping[str, str]) -> FakeLocalRun:
        self.starts.append((request, dict(env_overlay)))
        if self.start_error is not None:
            raise self.start_error
        run = FakeLocalRun(
            request,
            pid=4242 + len(self.runs),
            exit_code=self.exit_code,
            stdout=self.stdout,
            stderr=self.stderr,
            meta_status=self.meta_status,
            hang=self.hang,
        )
        self.runs.append(run)
        return run


class FakeSeatHost:
    """SeatHostInterface in memory: records its calls; `refuse=True` makes consume raise
    LoopInstanceRefused, as the broker does for a second instance of a model."""

    def __init__(
        self,
        *,
        loop_id: Loop = Loop.SOVEREIGNLOOP,
        seat: str = "gpt-oss-20b",
        model: str | None = "gpt-oss:20b",
        refuse: bool = False,
    ) -> None:
        self._loop_id = loop_id
        self._seat = seat
        self._model = model
        self.refuse = refuse
        self._consuming = False
        self.calls: list[str] = []
        self._busy = False
        self.active: list[UUID] = []
        self.controls: list[tuple[UUID, RunControlCommand, str | None]] = []
        self.lower_attempt_stops: list[tuple[str, int]] = []
        self.stops: list[float] = []
        self.on_run_finished: Callable[[str], Awaitable[None]] | None = None

    @property
    def loop_id(self) -> Loop:
        return self._loop_id

    @property
    def seat(self) -> str:
        return self._seat

    @property
    def model(self) -> str | None:
        return self._model

    @property
    def consuming(self) -> bool:
        return self._consuming

    async def declare(self) -> None:
        self.calls.append("declare")

    async def consume(self) -> None:
        self.calls.append("consume")
        if self.refuse:
            raise LoopInstanceRefused(f"vibey.runs.{self._loop_id.value}.{self._seat}")
        self._consuming = True

    async def cancel(self) -> None:
        self.calls.append("cancel")
        self._consuming = False

    async def start(self) -> None:
        await self.declare()
        await self.consume()

    @property
    def busy(self) -> bool:
        return self._busy

    @busy.setter
    def busy(self, value: bool) -> None:
        self._busy = value

    def active_run_ids(self) -> tuple[UUID, ...]:
        return tuple(self.active)

    def control(self, run_id: UUID, command: RunControlCommand, text: str | None) -> bool:
        self.controls.append((run_id, command, text))
        return run_id in self.active

    def stop_lower_attempts(self, key: str, attempt: int) -> tuple[UUID, ...]:
        self.lower_attempt_stops.append((key, attempt))
        return tuple(self.active)

    def set_on_run_finished(self, callback: Callable[[str], Awaitable[None]] | None) -> None:
        self.on_run_finished = callback

    async def stop(self, grace_seconds: float) -> None:
        self.stops.append(grace_seconds)
        await self.cancel()

    async def finish_run(self) -> None:
        """Test helper: a run on this seat ended; call the callback as SeatHost does."""
        self._busy = False
        if self.on_run_finished is not None:
            await self.on_run_finished(self._seat)


class InMemoryWorktreeFence:
    """WorktreeFenceInterface in memory, keyed by str(cwd). It never breaks a stale lock
    (it has no clock); a superseding stop is recorded in `stops`, not written."""

    def __init__(self) -> None:
        self.holders: dict[str, FenceHolder] = {}
        self.marks: dict[tuple[str, str], int] = {}
        self.stops: list[UUID] = []

    def acquire(self, cwd: Path, holder: FenceHolder) -> FenceDecision:
        place = str(cwd)
        if holder.key is not None:
            high = self.marks.get((place, holder.key))
            if high is not None and holder.attempt < high:
                return FenceDecision(FenceOutcome.SUPERSEDED)
            self.marks[(place, holder.key)] = holder.attempt
        existing = self.holders.get(place)
        if existing is None or existing.run_id == holder.run_id:
            self.holders[place] = holder
            return FenceDecision(FenceOutcome.ACQUIRED)
        same_key = holder.key is not None and existing.key == holder.key
        if same_key and existing.attempt < holder.attempt:
            self.stops.append(existing.run_id)
            return FenceDecision(FenceOutcome.BUSY_SUPERSEDING, holder_run_id=existing.run_id)
        return FenceDecision(FenceOutcome.BUSY, holder_run_id=existing.run_id)

    def release(self, cwd: Path, run_id: UUID) -> bool:
        existing = self.holders.get(str(cwd))
        if existing is None or existing.run_id != run_id:
            return False
        del self.holders[str(cwd)]
        return True

    def high_water(self, cwd: Path, key: str) -> int | None:
        return self.marks.get((str(cwd), key))


class FakeModelRuntime:
    """ModelRuntimeInterface in memory: `loaded=None` is an unreachable runtime. A
    successful unload removes the model from what is loaded."""

    def __init__(
        self,
        loaded: tuple[str, ...] | None = (),
        *,
        base_url: str = "http://127.0.0.1:11434",
        unload_result: bool = True,
    ) -> None:
        self.resident = loaded
        self._base_url = base_url
        self.unload_result = unload_result
        self.unloads: list[str] = []

    @property
    def base_url(self) -> str:
        return self._base_url

    async def loaded(self) -> tuple[str, ...] | None:
        return self.resident

    async def unload(self, model: str) -> bool:
        self.unloads.append(model)
        if self.unload_result and self.resident is not None:
            self.resident = tuple(name for name in self.resident if name != model)
        return self.unload_result


class FakeOllamaJsonTransport:
    """OllamaJsonTransportInterface in memory: answers by URL. An Exception answer is
    raised; a URL with no answer is unreachable (OSError)."""

    def __init__(self, answers: Mapping[str, dict[str, object] | Exception] | None = None) -> None:
        self.answers = dict(answers or {})
        self.calls: list[tuple[str, str, dict[str, object] | None, int]] = []

    async def post_json(
        self, url: str, payload: Mapping[str, object], *, timeout: int
    ) -> dict[str, object]:
        self.calls.append(("POST", url, dict(payload), timeout))
        return self._answer(url)

    async def get_json(self, url: str, *, timeout: int) -> dict[str, object]:
        self.calls.append(("GET", url, None, timeout))
        return self._answer(url)

    def _answer(self, url: str) -> dict[str, object]:
        answer = self.answers.get(url, OSError(f"connection refused: {url}"))
        if isinstance(answer, Exception):
            raise answer
        return answer


class FakeResidentScheduler:
    """ResidentSeatSchedulerInterface in memory: `next_seat` scripts the next switch."""

    def __init__(
        self,
        *,
        resident_seat: str = "gpt-oss-20b",
        resident_model: str = "gpt-oss:20b",
        next_seat: str | None = None,
    ) -> None:
        self._resident_seat = resident_seat
        self._resident_model = resident_model
        self.next_seat = next_seat
        self.started = False
        self.finished: list[str] = []
        self.ticks = 0
        self._stopping = asyncio.Event()

    @property
    def resident_seat(self) -> str:
        return self._resident_seat

    @property
    def resident_model(self) -> str:
        return self._resident_model

    async def start(self) -> None:
        self.started = True

    async def on_run_finished(self, seat: str) -> None:
        self.finished.append(seat)
        await self.tick()

    async def tick(self) -> str | None:
        self.ticks += 1
        target, self.next_seat = self.next_seat, None
        if target is not None:
            self._resident_seat = target
        return target

    async def run_forever(self) -> None:
        await self._stopping.wait()

    async def stop(self) -> None:
        self._stopping.set()


class FakeMeasuredResidencyBounds:
    """MeasuredResidencyBoundsInterface in memory: `tuned` overrides the defaults."""

    def __init__(self, *, tuned: ResidencyBounds | None = None) -> None:
        self.tuned = tuned
        self.asked: list[str] = []

    async def bounds(self, model: str, defaults: ResidencyBounds) -> ResidencyBounds:
        self.asked.append(model)
        return self.tuned or defaults


class FakeLoopRouter:
    """LoopRouterInterface in memory: routes every request to the scripted engine and
    seat, or answers UNROUTABLE when none is scripted."""

    def __init__(
        self,
        *,
        engine_id: str | None = None,
        seat: str | None = None,
        model: str | None = None,
        reason: str = "",
    ) -> None:
        self.engine_id = engine_id
        self.seat = seat
        self.model = model
        self.reason = reason
        self.requests: list[RouteRequest] = []
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True

    async def route(self, request: RouteRequest) -> RunRouted:
        self.requests.append(request)
        routed = self.engine_id is not None and self.seat is not None
        return RunRouted(
            route_id=request.route_id,
            loop_id=request.loop_id,
            status=RouteStatus.ROUTED if routed else RouteStatus.UNROUTABLE,
            engine_id=self.engine_id if routed else None,
            seat=self.seat if routed else None,
            model=self.model if routed else None,
            switched=False,
            reason=self.reason or ("" if routed else "FakeLoopRouter has no scripted route"),
            routed_at=request.requested_at,
            route_ms=0.0,
            seat_depth=None,
            seat_oldest_wait_seconds=None,
        )


class FakeDeadLetterReplier:
    """DeadLetterReplierInterface in memory: records whether it is running."""

    def __init__(self) -> None:
        self.started = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.started = False


class FakeControlConsumer:
    """ControlConsumerInterface in memory: records whether it is running."""

    def __init__(self) -> None:
        self.started = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.started = False


class FakeProbeConsumer:
    """ProbeConsumerInterface in memory: records whether it is running."""

    def __init__(self) -> None:
        self.started = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.started = False


class FakeLoopServiceProcess:
    """LoopServiceProcessInterface in memory: records its lifecycle calls."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self._stopping = asyncio.Event()

    async def start(self) -> None:
        self.calls.append("start")

    async def run_forever(self) -> None:
        self.calls.append("run_forever")
        await self._stopping.wait()

    async def stop(self, grace_seconds: float) -> None:
        self.calls.append(f"stop:{grace_seconds}")
        self._stopping.set()


class UnreachableAmqpClient(InMemoryAmqpClient):
    """A broker that refuses every connection."""

    def __init__(self, error: str = "connection refused") -> None:
        super().__init__()
        self.error = error
        self.attempts = 0

    async def connect(self) -> None:
        self.attempts += 1
        raise AmqpNotConnected(self.error)
