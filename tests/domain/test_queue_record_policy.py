# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which ledger events are records about the queue, not about the project."""

from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.services.interfaces.queue_record_policy_interface import (
    QueueRecordPolicyInterface,
)
from vibey.domain.engine.services.queue_record_policy import QueueRecordPolicy


def test_it_satisfies_its_interface() -> None:
    assert isinstance(QueueRecordPolicy(), QueueRecordPolicyInterface)


def test_every_job_event_and_every_reap_is_a_queue_record() -> None:
    policy = QueueRecordPolicy()
    queue = {k for k in EventKind if k.value.startswith("Job") and k is not EventKind.JOB_FAILED}

    assert {k for k in EventKind if policy.describes_a_job(k)} == queue | {EventKind.QUEUE_REAPED}


def test_a_kind_read_as_text_is_judged_like_the_enum() -> None:
    policy = QueueRecordPolicy()

    assert policy.describes_a_job("JobSucceeded")
    assert not policy.describes_a_job("PhaseTransitioned")
    assert not policy.describes_a_job("SomethingNewer")
    assert not policy.describes_a_job(None)
