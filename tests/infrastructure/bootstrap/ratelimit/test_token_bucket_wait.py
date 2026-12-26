# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""How long a caller waits for the family's token bucket, on an injected clock (#840)."""

import math

from tests.fakes.system import FakeMonotonicClock
from vibey.infrastructure.bootstrap.services.token_bucket import TokenBucket


def test_a_bucket_with_a_token_needs_no_wait() -> None:
    bucket = TokenBucket(budget=2, refill_per_second=1.0, clock=FakeMonotonicClock())

    assert bucket.wait_seconds() == 0.0


def test_an_empty_bucket_waits_for_the_refill_and_waiting_takes_nothing() -> None:
    clock = FakeMonotonicClock()
    bucket = TokenBucket(budget=1, refill_per_second=0.5, clock=clock)
    assert bucket.consume()

    assert (bucket.wait_seconds(), bucket.wait_seconds()) == (2.0, 2.0)
    clock.sleep(1.0)
    assert bucket.wait_seconds() == 1.0
    clock.sleep(5.0)
    assert bucket.wait_seconds() == 0.0


def test_a_token_that_can_never_come_waits_forever() -> None:
    empty = TokenBucket(budget=1, refill_per_second=0.0, clock=FakeMonotonicClock())
    assert empty.consume()

    assert empty.wait_seconds() == math.inf
    assert TokenBucket(budget=1, refill_per_second=1.0).wait_seconds(2.0) == math.inf
