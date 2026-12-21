# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from datetime import datetime
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.test_harness_protocol_interface import (
    TestHarnessProtocolInterface,
)

if TYPE_CHECKING:
    from vibey.domain.engine.contracts.test_run_request import TestRunRequest
    from vibey.domain.engine.models.test_run_result import TestRunResult
    from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec


type TestHarnessMessage = TestRunRequest | TestRunResult


class TestHarnessProtocol(TestHarnessProtocolInterface):
    """The test harness's request and answer messages, and their strict codec (ADR-0045 sections 4 and
    12, sub-doctrine 8.e, issue #446).

    A test-run request crosses a process boundary in both harness backends: as a file handed to a
    detached supervisor (`local`) and as an AMQP message (`rabbitmq`). The answer comes back the same
    way. Like ADR-0044's run protocol the messages are pure, versioned and strictly decoded: an unknown
    key is refused rather than guessed at, so nothing can smuggle a field in.

    The raw values of the pass-through variables travel in the request, because the child needs them. The
    request also proves its own digests: `environment.env` must be the digests of those values.

    Pure: no I/O. "Absolute" is a string check, since `domain/` may not import `pathlib`.
    """

    REQUEST_SCHEMA: Final = "vibey.test.request/1"

    RESULT_SCHEMA: Final = "vibey.test.result/1"

    @staticmethod
    def _aware(moment: datetime, name: str) -> None:
        if moment.utcoffset() is None:
            raise ValueError(f"{name} must be timezone-aware")

    _REQUEST_KEYS: Final = frozenset(
        {
            "schema",
            "request_id",
            "cwd",
            "selection",
            "environment",
            "env",
            "fresh",
            "grant",
            "requested_at",
            "start_by",
            "requester",
        }
    )

    _RESULT_KEYS: Final = frozenset(
        {
            "schema",
            "request_id",
            "status",
            "backend",
            "run_id",
            "key",
            "outcome",
            "exit_code",
            "flaky",
            "flaky_runs",
            "recorded_at",
            "tested_tree",
            "output_tail",
            "gate_reports",
            "detail",
            "log_path",
        }
    )

    _SELECTION_KEYS: Final = frozenset({"command", "argv", "gates"})

    _GATE_KEYS: Final = frozenset({"include", "fail_under"})

    _ENVIRONMENT_KEYS: Final = frozenset({"python", "distributions", "database", "env"})

    _GATE_REPORT_KEYS: Final = frozenset({"include", "fail_under", "passed", "exit_code", "output"})

    @classmethod
    @functools.cache
    def test_harness_codec(cls) -> TestHarnessCodec:
        from vibey.domain.engine.services.test_harness_codec import TestHarnessCodec

        return TestHarnessCodec()

    """Stateless, so one instance serves every reader and writer."""
