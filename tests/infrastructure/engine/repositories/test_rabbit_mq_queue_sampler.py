# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The broker sampler: one measurement per queue, and a failure hides nothing."""

from datetime import UTC, datetime
from typing import cast

from vibey.application.engine.services.interfaces.measurement_source_interface import (
    MeasurementSourceInterface,
)
from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.repositories.interfaces.rabbit_mq_queue_sampler_interface import (
    RabbitMqQueueSamplerInterface,
)
from vibey.infrastructure.engine.repositories.rabbit_mq_queue_sampler import RabbitMqQueueSampler

NOW = datetime(2026, 1, 1, tzinfo=UTC)


class _Clock:
    def now(self) -> datetime:
        return NOW


class _Broker:
    """Only `queue_depth`: what the sampler asks of the AMQP client."""

    def __init__(self, depths: dict[str, int | None | Exception]) -> None:
        self.depths = depths
        self.asked: list[str] = []

    async def queue_depth(self, queue: str) -> int | None:
        self.asked.append(queue)
        found = self.depths[queue]
        if isinstance(found, Exception):
            raise found
        return found


def _sampler(broker: _Broker, *queues: str) -> RabbitMqQueueSampler:
    return RabbitMqQueueSampler(cast(AmqpClientInterface, broker), queues, clock=_Clock())


def test_it_satisfies_its_interfaces() -> None:
    sampler = _sampler(_Broker({}))

    assert isinstance(sampler, RabbitMqQueueSamplerInterface)
    assert isinstance(sampler, MeasurementSourceInterface)
    assert sampler.name == "rabbitmq"


async def test_each_named_queue_is_asked_once_and_empty_names_are_dropped() -> None:
    broker = _Broker({"b": 3, "a": 0})

    found = await _sampler(broker, "b", "", "a", "b").collect()

    assert broker.asked == ["b", "a"]
    assert [m.subject.name for m in found] == ["rabbitmq.b", "rabbitmq.a"]
    assert [m.by_metric[Metric.DEPTH] for m in found] == [3, 0]
    assert all(m.outcome is MeasuredOutcome.SAMPLED for m in found)
    assert all(m.subject.kind is SubjectKind.QUEUE for m in found)
    assert all((m.started_at, m.ended_at) == (NOW, NOW) for m in found)


async def test_an_unreachable_or_missing_queue_never_hides_the_others() -> None:
    broker = _Broker({"down": ConnectionError("x" * 900), "gone": None, "up": 1})

    down, gone, up = await _sampler(broker, "down", "gone", "up").collect()

    assert down.outcome is MeasuredOutcome.FAILED and down.readings == ()
    assert down.detail.startswith("ConnectionError: x") and len(down.detail) == 500
    assert gone.outcome is MeasuredOutcome.FAILED and gone.detail == "the queue does not exist"
    assert up.outcome is MeasuredOutcome.SAMPLED


async def test_no_queues_measure_nothing() -> None:
    assert await _sampler(_Broker({})).collect() == ()
