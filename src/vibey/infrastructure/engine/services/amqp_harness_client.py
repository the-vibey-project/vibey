# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The `rabbitmq` backend's requester: put the run on the machine's queue and wait for its
answer (sub-doctrine 8.e, ADR-0045 sections 3 and 12, issue #739)."""

import asyncio
from collections.abc import Mapping, Sequence
from pathlib import Path

import structlog

from vibey.domain.engine.contracts.malformed_test_harness_message import (
    MalformedTestHarnessMessage,
)
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.services.coverage_gate import CoverageGate
from vibey.domain.engine.services.interfaces.test_harness_codec_interface import (
    TestHarnessCodecInterface,
)
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.interfaces.amqp_harness_client_interface import (
    AmqpHarnessClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.reuse_fast_path_interface import (
    ReuseFastPathInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_names_interface import (
    TestHarnessNamesInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_request_builder_interface import (
    TestHarnessRequestBuilderInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
    TestHarnessSettingsInterface,
)


class AmqpHarnessClient(AmqpHarnessClientInterface):
    """Publishes persistent and mandatory with no expiration (`start_by` travels in the body),
    and waits on its own exclusive reply queue, correlated by request id."""

    BACKEND = "rabbitmq"
    STILL_GOING = "the run is queued or running; run the same command again to receive its result"

    logger = structlog.get_logger(__name__)

    def __init__(
        self,
        *,
        client: AmqpClientInterface,
        names: TestHarnessNamesInterface,
        codec: TestHarnessCodecInterface,
        builder: TestHarnessRequestBuilderInterface,
        fast_path: ReuseFastPathInterface,
        settings: TestHarnessSettingsInterface,
    ) -> None:
        self._client = client
        self._names = names
        self._codec = codec
        self._builder = builder
        self._fast_path = fast_path
        self._settings = settings
        self._reply = ""
        self._tag: str | None = None
        self._opening = asyncio.Lock()
        self._pending: dict[str, asyncio.Future[TestRunResult]] = {}

    async def unavailable_reason(self) -> str | None:
        queue = self._names.request_queue()
        try:
            count = await self._client.consumer_count(queue)
        except Exception as exc:  # any failure to ask means the queue cannot be used
            return f"broker unreachable: {exc}"
        if count is None:
            return f"no harness service has declared {queue}"
        if count == 0:
            return f"no harness service consumes {queue}"
        return None

    async def request(
        self,
        *,
        cwd: Path,
        argv: Sequence[str],
        gates: Sequence[CoverageGate],
        fresh: bool,
        grant: bool = False,
        environ: Mapping[str, str],
    ) -> TestRunResult:
        request = await self._builder.build(
            cwd=cwd, argv=argv, gates=gates, fresh=fresh, grant=grant, environ=environ
        )
        answered: TestRunResult | None = await self._fast_path.answer(request)
        if answered is not None:
            return answered
        return await self.submit(request)

    async def submit(self, request: TestRunRequest) -> TestRunResult:
        reply_to = await self._reply_queue()
        key = str(request.request_id)
        waiting: asyncio.Future[TestRunResult] = asyncio.get_running_loop().create_future()
        self._pending[key] = waiting
        try:
            await self._client.publish(
                self._names.exchange(),
                self._names.routing_key(),
                self._codec.to_bytes(request),
                AmqpProperties(
                    message_id=key,
                    correlation_id=key,
                    reply_to=reply_to,
                    type="test.request",
                    delivery_mode=2,
                ),
                mandatory=True,
            )
            async with asyncio.timeout(self._settings.wait_seconds):
                return await waiting
        except TimeoutError:
            return self._still_running(request)
        finally:
            self._pending.pop(key, None)

    async def close(self) -> None:
        if self._tag is not None:
            await self._client.cancel(self._tag)
            self._tag = None

    async def _reply_queue(self) -> str:
        async with self._opening:
            if self._tag is None:
                self._reply = await self._client.declare_queue(
                    "", durable=False, exclusive=True, auto_delete=True
                )
                self._tag = await self._client.consume(
                    self._reply, prefetch=16, handler=self._on_reply
                )
            return self._reply

    async def _on_reply(self, delivery: AmqpDeliveryInterface) -> None:
        correlation = delivery.properties.correlation_id
        waiting = self._pending.get(correlation or "")
        result = self._decode(delivery.body)
        if waiting is None or result is None or waiting.done():
            self.logger.warning("test_harness_reply_dropped", correlation_id=correlation)
        else:
            waiting.set_result(result)
        await delivery.complete()

    def _decode(self, body: bytes) -> TestRunResult | None:
        try:
            message = self._codec.from_bytes(body)
        except MalformedTestHarnessMessage:
            return None
        return message if isinstance(message, TestRunResult) else None

    def _still_running(self, request: TestRunRequest) -> TestRunResult:
        return TestRunResult(
            request_id=request.request_id,
            status=AnswerStatus.STILL_RUNNING,
            backend=self.BACKEND,
            run_id=None,
            key=None,
            outcome=None,
            exit_code=None,
            flaky=False,
            flaky_runs=(),
            recorded_at=None,
            tested_tree=None,
            output_tail="",
            gate_reports=(),
            detail=self.STILL_GOING,
            log_path=None,
        )
