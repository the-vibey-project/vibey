# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-memory stand-ins for the measurement ports (#643)."""

from collections import deque
from collections.abc import Sequence
from uuid import UUID

from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.measurement_scope import MeasurementScope
from vibey.domain.engine.models.subject_kind import SubjectKind


class InMemoryMeasurements:
    """A measurement port that keeps what it is given."""

    def __init__(self) -> None:
        self.recorded: list[Measurement] = []
        self._failure: BaseException | None = None

    async def record(self, measurement: Measurement) -> None:
        failure, self._failure = self._failure, None
        if failure is not None:
            raise failure
        self.recorded.append(measurement)

    def fail_next(self, exc: BaseException) -> None:
        """Make the next `record` raise `exc` and keep nothing."""
        self._failure = exc

    def of(self, kind: SubjectKind) -> tuple[Measurement, ...]:
        return tuple(m for m in self.recorded if m.subject.kind is kind)

    def named(self, name: str) -> tuple[Measurement, ...]:
        return tuple(m for m in self.recorded if m.subject.name == name)


class ScriptedMeasurementSource:
    """A source that replays scripted batches, then runs dry."""

    def __init__(
        self, name: str, batches: Sequence[tuple[Measurement, ...] | BaseException] = ()
    ) -> None:
        self._name = name
        self._batches = deque(batches)
        self.calls = 0

    @property
    def name(self) -> str:
        return self._name

    async def collect(self) -> tuple[Measurement, ...]:
        self.calls += 1
        if not self._batches:
            return ()
        batch = self._batches.popleft()
        if isinstance(batch, BaseException):
            raise batch
        return batch


class InMemoryFleetLedgerProject:
    """The fleet ledger project with no table: it counts the calls that ensured it."""

    def __init__(self, project_id: UUID = MeasurementScope.FLEET_PROJECT_ID) -> None:
        self._project_id = project_id
        self._failure: BaseException | None = None
        self.ensures = 0

    @property
    def project_id(self) -> UUID:
        return self._project_id

    async def ensure(self) -> UUID:
        failure, self._failure = self._failure, None
        if failure is not None:
            raise failure
        self.ensures += 1
        return self._project_id

    def fail_next(self, exc: BaseException) -> None:
        """Make the next `ensure` raise `exc`."""
        self._failure = exc
