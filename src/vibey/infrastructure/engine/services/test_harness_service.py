# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The harness service: one machine's queue, one run at a time (sub-doctrine 8.e, ADR-0045
sections 9 and 12, issue #738)."""

import asyncio
from uuid import UUID, uuid4

from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_test_harness_message import (
    MalformedTestHarnessMessage,
)
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.answer_status import AnswerStatus
from vibey.domain.engine.models.dead_letter import DeadLetter
from vibey.domain.engine.models.test_outcome import TestOutcome
from vibey.domain.engine.models.test_run_result import TestRunResult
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
from vibey.infrastructure.engine.services.harness_instance import HarnessInstance
from vibey.infrastructure.engine.services.interfaces.harness_instance_interface import (
    HarnessInstanceInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_names_interface import (
    TestHarnessNamesInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_run_store_interface import (
    TestHarnessRunStoreInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_service_interface import (
    TestHarnessServiceInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
    TestHarnessSettingsInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_topology_interface import (
    TestHarnessTopologyInterface,
)


class TestHarnessService(TestHarnessServiceInterface):
    """One delivery at a time. The instance stores the answer, the answer is published to the
    requester, then the delivery is settled. A run cut short is requeued, never answered."""

    __test__ = False

    BACKEND = "rabbitmq"

    def __init__(
        self,
        *,
        client: AmqpClientInterface,
        names: TestHarnessNamesInterface,
        topology: TestHarnessTopologyInterface,
        instance: HarnessInstanceInterface,
        codec: TestHarnessCodecInterface,
        store: TestHarnessRunStoreInterface,
        clock: ClockInterface,
        settings: TestHarnessSettingsInterface,
        logger: LoggerInterface,
    ) -> None:
        self._client = client
        self._names = names
        self._topology = topology
        self._instance = instance
        self._codec = codec
        self._store = store
        self._clock = clock
        self._settings = settings
        self._logger = logger
        self._tag: str | None = None
        self._reconciling: asyncio.Task[None] | None = None
        self._idle = asyncio.Event()
        self._idle.set()

    async def start(self) -> None:
        await self._topology.declare()
        self._tag = await self._client.consume(
            self._names.request_queue(), prefetch=1, handler=self._on_delivery
        )
        self._reconciling = asyncio.create_task(self._reconcile_forever())

    async def reconcile(self) -> int:
        handled = 0
        while (delivery := await self._client.get(self._names.dead_queue())) is not None:
            await self._record_dead(delivery)
            handled += 1
        return handled

    async def stop(self, *, grace_seconds: float) -> None:
        if self._tag is not None:
            await self._client.cancel(self._tag)
            self._tag = None
        if self._reconciling is not None:
            self._reconciling.cancel()
            await asyncio.gather(self._reconciling, return_exceptions=True)
            self._reconciling = None
        if self._idle.is_set():
            return
        try:
            async with asyncio.timeout(grace_seconds):
                await self._idle.wait()
        except TimeoutError:
            await self._instance.abandon_current()
            await self._idle.wait()

    async def _reconcile_forever(self) -> None:
        while True:
            await asyncio.sleep(self._settings.reconcile_interval_seconds)
            try:
                await self.reconcile()
            except Exception as exc:  # the next tick tries again; a dead task would not
                self._logger.error("test_harness_reconcile_failed", error=str(exc))

    async def _on_delivery(self, delivery: AmqpDeliveryInterface) -> None:
        self._idle.clear()
        try:
            await self._handle(delivery)
        finally:
            self._idle.set()

    async def _handle(self, delivery: AmqpDeliveryInterface) -> None:
        request = self._decode(delivery)
        if request is None:
            self._logger.warning(
                "test_harness_malformed_request", message_id=delivery.properties.message_id
            )
            await delivery.dead_letter()
            return
        result: TestRunResult = await self._instance.handle(
            request, delivery_count=delivery.delivery_count
        )
        if result.outcome is TestOutcome.ABANDONED:
            await delivery.abandon()
            return
        await self._reply(delivery, request.request_id, result)
        dead = result.outcome is not None and result.outcome.is_dead_letter()
        if result.status is AnswerStatus.EXECUTED and dead:
            await delivery.dead_letter()
        else:
            await delivery.complete()

    def _decode(self, delivery: AmqpDeliveryInterface) -> TestRunRequest | None:
        try:
            message = self._codec.from_bytes(delivery.body)
        except MalformedTestHarnessMessage:
            return None
        return message if isinstance(message, TestRunRequest) else None

    async def _reply(
        self, delivery: AmqpDeliveryInterface, request_id: UUID, result: TestRunResult
    ) -> None:
        reply_to = delivery.properties.reply_to
        if not reply_to:
            return
        try:
            await self._client.publish(
                "",
                reply_to,
                self._codec.to_bytes(result),
                AmqpProperties(correlation_id=str(request_id), type="test.result"),
                mandatory=False,
            )
        except Exception as exc:  # the requester is gone; the answer is already stored
            self._logger.warning(
                "test_harness_reply_failed", request_id=str(request_id), error=str(exc)
            )

    async def _record_dead(self, delivery: AmqpDeliveryInterface) -> None:
        request = self._decode(delivery)
        if request is None:
            self._store.put_malformed(
                delivery.body,
                message_id=delivery.properties.message_id,
                reason="undecodable request in the dead queue",
                received_at=self._clock.now(),
            )
        elif self._store.dead_letter_for_request(request.request_id) is None:
            reason = (
                f"the request exceeded the delivery limit ({delivery.delivery_count} "
                "deliveries) before the service recorded it"
            )
            run_id = uuid4()
            self._store.dead_letter(
                DeadLetter.from_request(
                    request,
                    run_id=run_id,
                    outcome=TestOutcome.CRASHED,
                    reason=reason,
                    record=None,
                    at=self._clock.now(),
                )
            )
            result = self._crashed(request.request_id, run_id, reason)
            self._store.put_answer(result)
            await self._reply(delivery, request.request_id, result)
        await delivery.complete()

    def _crashed(self, request_id: UUID, run_id: UUID, reason: str) -> TestRunResult:
        return TestRunResult(
            request_id=request_id,
            status=AnswerStatus.EXECUTED,
            backend=self.BACKEND,
            run_id=run_id,
            key=HarnessInstance.UNKEYED,
            outcome=TestOutcome.CRASHED,
            exit_code=None,
            flaky=False,
            flaky_runs=(),
            recorded_at=self._clock.now(),
            tested_tree=None,
            output_tail="",
            gate_reports=(),
            detail=reason,
            log_path=None,
        )
