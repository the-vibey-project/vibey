# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The caller-side RPC over the bus (ADR-0046 §3): route a job, submit a run, read replies.

One private, exclusive, server-named reply queue per client, one consumer on it, and one
mailbox per correlation id being waited on. A reply nobody waits for, or one that does not
decode, is acknowledged and dropped: the queue is this process's own mailbox.
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from datetime import timedelta
from uuid import uuid4

from vibey.application.engine.models.engine_queue_saturated import EngineQueueSaturated
from vibey.application.engine.services.interfaces.clock_interface import ClockInterface
from vibey.application.engine.services.interfaces.logger_interface import LoggerInterface
from vibey.domain.engine.contracts.malformed_run_message import MalformedRunMessage
from vibey.domain.engine.contracts.route_request import RouteRequest
from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.models.run_accepted import RunAccepted
from vibey.domain.engine.models.run_control import RunControl
from vibey.domain.engine.models.run_progress import RunProgress
from vibey.domain.engine.models.run_purpose import RunPurpose
from vibey.domain.engine.models.run_result import RunResult
from vibey.domain.engine.models.run_routed import RunRouted
from vibey.domain.engine.models.run_status import RunStatus
from vibey.domain.engine.services.engine_loop import EngineLoop
from vibey.domain.engine.services.interfaces.run_protocol_codec_interface import (
    RunProtocolCodecInterface,
)
from vibey.domain.engine.services.interfaces.run_queue_names_interface import (
    RunQueueNamesInterface,
)
from vibey.domain.engine.services.run_protocol import RunMessage
from vibey.infrastructure.bootstrap.models.amqp_properties import AmqpProperties
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.bootstrap.services.interfaces.amqp_delivery_interface import (
    AmqpDeliveryInterface,
)
from vibey.infrastructure.engine.services.interfaces.loop_client_interface import (
    LoopClientInterface,
)


class LoopClient(LoopClientInterface):
    """The one correlation mechanism every caller of a loop shares (sub-doctrine 10.e)."""

    REPLY_PREFETCH = 256

    PROBE_CALLER = "loop-probe"

    def __init__(
        self,
        *,
        amqp: AmqpClientInterface,
        names: RunQueueNamesInterface,
        codec: RunProtocolCodecInterface,
        clock: ClockInterface,
        logger: LoggerInterface | None = None,
    ) -> None:
        self._amqp = amqp
        self._names = names
        self._codec = codec
        self._clock = clock
        self._logger = logger
        self._reply_queue: str | None = None
        self._tag: str | None = None
        # A None in a mailbox means the client is stopping: no answer is coming.
        self._pending: dict[str, asyncio.Queue[RunMessage | None]] = {}

    async def start(self) -> None:
        if self._tag is not None:
            return
        self._reply_queue = await self._amqp.declare_queue("", exclusive=True, auto_delete=True)
        self._tag = await self._amqp.consume(
            self._reply_queue, prefetch=self.REPLY_PREFETCH, handler=self._on_reply
        )

    async def stop(self) -> None:
        for mailbox in self._pending.values():
            mailbox.put_nowait(None)
        self._pending.clear()
        if self._tag is not None:
            tag, self._tag, self._reply_queue = self._tag, None, None
            await self._amqp.cancel(tag)

    async def route(self, request: RouteRequest, *, wait: timedelta) -> RunRouted | None:
        correlation_id = str(request.route_id)
        with self._mailbox(correlation_id) as mailbox:
            await self._publish(request, correlation_id, self._require_reply_queue())
            with suppress(TimeoutError):
                async with asyncio.timeout(wait.total_seconds()):
                    while True:
                        reply = await mailbox.get()
                        if reply is None or isinstance(reply, RunRouted):
                            return reply
        return None

    async def submit_and_wait(
        self,
        request: RunRequest,
        *,
        accept_wait: timedelta,
        run_wait: timedelta,
        on_progress: Callable[[RunProgress], None] | None = None,
        on_accepted: Callable[[RunAccepted], None] | None = None,
    ) -> RunResult:
        correlation_id = str(request.run_id)
        with self._mailbox(correlation_id) as mailbox:
            await self._publish(request, correlation_id, self._require_reply_queue())
            early = await self._accepted(mailbox, accept_wait, on_progress)
            if isinstance(early, RunResult):
                return early
            if early is None:
                raise EngineQueueSaturated(
                    self._clock.now() + accept_wait,
                    f"no {request.loop_id.value} seat accepted run {request.run_id} within "
                    f"{accept_wait.total_seconds():g}s",
                )
            if on_accepted is not None:
                on_accepted(early)
            # An accepted run is a real attempt: a lost result ends it with a status the
            # caller can settle, never an exception.
            with suppress(TimeoutError):
                async with asyncio.timeout(run_wait.total_seconds()):
                    while True:
                        reply = await mailbox.get()
                        if reply is None:
                            break
                        if isinstance(reply, RunResult):
                            return reply
                        self._forward(reply, on_progress)
        return self._lost(request, run_wait)

    async def submit(self, request: RunRequest) -> str:
        message_id = str(request.run_id)
        await self._publish(request, message_id, None)
        return message_id

    async def probe(
        self,
        loop_id: Loop,
        args: tuple[str, ...],
        *,
        cwd: str,
        timeout: timedelta,
        engine_id: str | None = None,
    ) -> RunResult | None:
        now = self._clock.now()
        request = RunRequest(
            run_id=uuid4(),
            loop_id=loop_id,
            engine_id=engine_id or EngineLoop.DEFAULT_ADAPTER[loop_id].value,
            route_id=None,
            model_pin=None,
            purpose=RunPurpose.PROBE,
            args=args,
            cwd=cwd,
            run_dir=None,
            supersedes=None,
            deadline_seconds=max(1, math.ceil(timeout.total_seconds())),
            # Half the wait: a loop too busy to start the probe then still answers, with its
            # refusal, before this caller gives up and calls the router silent.
            start_by=now + timeout / 2,
            capture_output=True,
            requested_at=now,
            caller=self.PROBE_CALLER,
        )
        correlation_id = str(request.run_id)
        with self._mailbox(correlation_id) as mailbox:
            await self._publish(
                request,
                correlation_id,
                self._require_reply_queue(),
                key=self._names.probe_key(loop_id),
            )
            with suppress(TimeoutError):
                async with asyncio.timeout(timeout.total_seconds()):
                    while True:
                        reply = await mailbox.get()
                        if reply is None or isinstance(reply, RunResult):
                            return reply
        return None

    async def publish_control(self, loop_id: Loop, control: RunControl) -> None:
        # A control gets no reply: its effect shows in the run's own result.
        await self._amqp.publish(
            self._names.control_exchange(),
            self._names.control_keys(loop_id)[0],
            self._codec.to_bytes(control),
            AmqpProperties(message_id=str(uuid4()), type=type(control).__name__),
        )

    async def _accepted(
        self,
        mailbox: asyncio.Queue[RunMessage | None],
        accept_wait: timedelta,
        on_progress: Callable[[RunProgress], None] | None,
    ) -> RunAccepted | RunResult | None:
        """The acceptance, or the result of a run the loop refused without accepting; None
        when neither came in time."""
        with suppress(TimeoutError):
            async with asyncio.timeout(accept_wait.total_seconds()):
                while True:
                    reply = await mailbox.get()
                    if reply is None or isinstance(reply, RunAccepted | RunResult):
                        return reply
                    self._forward(reply, on_progress)
        return None

    @staticmethod
    def _forward(reply: RunMessage, on_progress: Callable[[RunProgress], None] | None) -> None:
        if on_progress is not None and isinstance(reply, RunProgress):
            on_progress(reply)

    def _lost(self, request: RunRequest, run_wait: timedelta) -> RunResult:
        return RunResult(
            run_id=request.run_id,
            status=RunStatus.DEADLINE_EXCEEDED,
            exit_code=None,
            meta_status=None,
            started_at=None,
            finished_at=self._clock.now(),
            detail=f"no result within {run_wait.total_seconds():g}s of acceptance",
            stdout=None,
            stderr=None,
            cached_at=None,
        )

    @contextmanager
    def _mailbox(self, correlation_id: str) -> Iterator[asyncio.Queue[RunMessage | None]]:
        mailbox: asyncio.Queue[RunMessage | None] = asyncio.Queue()
        self._pending[correlation_id] = mailbox
        try:
            yield mailbox
        finally:
            self._pending.pop(correlation_id, None)

    def _require_reply_queue(self) -> str:
        if self._reply_queue is None:
            raise RuntimeError("LoopClient.start() has not been called")
        return self._reply_queue

    async def _publish(
        self,
        message: RouteRequest | RunRequest,
        message_id: str,
        reply_to: str | None,
        *,
        key: str | None = None,
    ) -> None:
        await self._amqp.publish(
            self._names.runs_exchange(),
            key or self._names.intake_key(message.loop_id),
            self._codec.to_bytes(message),
            AmqpProperties(
                message_id=message_id,
                correlation_id=message_id,
                reply_to=reply_to,
                type=type(message).__name__,
            ),
        )

    async def _on_reply(self, delivery: AmqpDeliveryInterface) -> None:
        # Acknowledged first: the queue is private, and a crash between ack and dispatch
        # must not strand a reply nobody would ever consume again.
        await delivery.complete()
        correlation_id = delivery.properties.correlation_id
        mailbox = self._pending.get(correlation_id or "")
        if mailbox is None:
            return
        try:
            message = self._codec.from_bytes(delivery.body)
        except MalformedRunMessage as exc:
            if self._logger is not None:
                self._logger.warning(
                    "loop.reply.malformed", correlation_id=correlation_id, error=str(exc)
                )
            return
        mailbox.put_nowait(message)
