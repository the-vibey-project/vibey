# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar
from uuid import UUID

from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.value_digest import ValueDigest


@dataclass(frozen=True, slots=True)
class TestRunRequest:
    """Please run this selection in this environment, and answer."""

    __test__: ClassVar[bool] = False

    request_id: UUID
    cwd: str
    selection: TestSelection
    environment: TestEnvironment
    env: tuple[tuple[str, str], ...]
    fresh: bool
    grant: bool
    requested_at: datetime
    start_by: datetime
    requester: str

    def __post_init__(self) -> None:
        from vibey.domain.engine.services.test_harness_protocol import TestHarnessProtocol

        if not self.cwd.startswith("/"):
            raise ValueError(f"cwd must be an absolute path, got {self.cwd!r}")
        names = [name for name, _ in self.env]
        if any(later <= earlier for earlier, later in zip(names, names[1:], strict=False)):
            raise ValueError("env names must be strictly increasing: sorted and unique")
        TestHarnessProtocol._aware(self.requested_at, "requested_at")
        TestHarnessProtocol._aware(self.start_by, "start_by")
        if self.start_by < self.requested_at:
            raise ValueError("start_by must not be before requested_at")
        if not self.requester:
            raise ValueError("requester must not be empty")
        if self.environment.env != tuple((n, ValueDigest.of(v)) for n, v in self.env):
            raise ValueError("the environment's digests do not match the request's values")
