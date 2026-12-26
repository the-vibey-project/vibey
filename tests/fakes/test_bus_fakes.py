# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The in-memory Service Bus keeps the peek-lock rules the consumers rely on."""

from __future__ import annotations

import pytest

from tests.fakes.bootstrap_service_bus import InMemoryServiceBus, MessageLockLostError


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_service_bus_peek_lock_complete_abandon_dead_letter() -> None:
    bus = InMemoryServiceBus(clock=Clock())
    sender = bus.get_queue_sender(queue_name="jobs")
    for body in ("done", "again", "poison"):
        sender.send_messages(body)
    receiver = bus.get_queue_receiver(queue_name="jobs")

    done, again, poison = receiver.receive_messages(max_message_count=10)
    assert receiver.receive_messages() == []  # every message is locked
    receiver.complete_message(done)
    receiver.abandon_message(again)
    receiver.dead_letter_message(poison, reason="bad", error_description="unreadable")

    (back,) = receiver.receive_messages(max_message_count=10)
    assert (back.body, back.delivery_count) == ("again", 2)
    assert [(d.body, d.reason) for d in bus.dead_letters("jobs")] == [("poison", "bad")]
    with pytest.raises(MessageLockLostError):
        receiver.complete_message(done)


def test_service_bus_lock_expiry_redelivers_and_counts() -> None:
    clock = Clock()
    bus = InMemoryServiceBus(clock=clock, lock_seconds=30.0, max_delivery_count=2)
    bus.get_queue_sender(queue_name="jobs").send_messages("slow")
    receiver = bus.get_queue_receiver(queue_name="jobs")

    (first,) = receiver.receive_messages()
    clock.now = 31.0
    with pytest.raises(MessageLockLostError):
        receiver.complete_message(first)
    (second,) = receiver.receive_messages()
    assert second.delivery_count == 2

    clock.now = 62.0
    assert receiver.receive_messages() == []  # delivered as often as the queue allows
    assert [d.reason for d in bus.dead_letters("jobs")] == ["MaxDeliveryCountExceeded"]
