# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import ClassVar

from vibey.domain.engine.models.queue_attachment import (
    QueueAttachment,
)
from vibey.domain.engine.services.interfaces.broker_policy_interface import BrokerPolicyInterface
from vibey.domain.engine.services.policy_document import PolicyDocument


@dataclass(frozen=True, slots=True)
class BrokerPolicy(BrokerPolicyInterface):
    """The broker policies vibey reconciles onto the queues it owns, from ``[queue.reap]``.

    ``consumer-timeout`` bounds a hung handler at the broker (a): past it the broker
    closes the channel and every delivery it held is requeued. ``delivery-limit`` bounds a
    poison message (c) on a quorum queue: past it the broker dead-letters it.

    **Two policies, one per queue type** (#1108 review finding 2). Observed on the pinned
    image (RabbitMQ 4.3.6): a policy whose definition holds ``delivery-limit`` does not
    attach to a classic queue at all -- it did not merely ignore the key, it left the queue
    with no policy, so its ``consumer-timeout`` never applied either. So quorum queues get
    ``name`` (both keys, ``apply-to: quorum_queues``) and classic queues get
    ``<name>-classic`` (``consumer-timeout`` only, ``apply-to: classic_queues``).

    **And one for quorum dead-letter queues**, ``<name>-dead``, without ``delivery-limit``
    and one priority higher. A policy's limit overrides a queue's own ``-1``, and a
    dead-letter queue has nowhere to send what it gives up on, so the limit deletes it.
    """

    name: str
    pattern: str
    consumer_timeout_ms: int
    delivery_limit: int
    priority: int = 0
    dead_letter_pattern: str = r"(\.dlq|\.dead)$"

    FOREIGN_CANARIES: ClassVar[tuple[str, ...]] = (
        "celery",
        "celery.pidbox",
        "celeryev.canary",
        "amq.gen-canary",
    )
    """Names on a shared broker that are certainly not vibey's: Plane's Celery queues and
    the broker's own server-named queues. A pattern that owns one would put a policy on it,
    and park its dead letters, so it is refused (#1108 review)."""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("a broker policy needs a name")
        patterns = (("pattern", self.pattern), ("dead_letter_pattern", self.dead_letter_pattern))
        for label, pattern in patterns:
            try:
                compiled = re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"{label} is not a regular expression: {exc}") from exc
            if compiled.search("") is not None:
                raise ValueError(
                    f"{label} {pattern!r} matches every queue name; name the queues it means"
                )
        foreign = [name for name in self.FOREIGN_CANARIES if self.owns(name)]
        if foreign:
            raise ValueError(
                f"pattern {self.pattern!r} would own {foreign[0]!r}, a queue vibey does not own"
            )
        if self.consumer_timeout_ms < 1:
            raise ValueError("consumer_timeout_ms must be at least 1")
        if self.delivery_limit < 1:
            raise ValueError("delivery_limit must be at least 1")
        if self.priority < 0:
            raise ValueError("priority must not be negative")

    def owns(self, queue: str) -> bool:
        return re.search(self.pattern, queue) is not None

    def is_dead_letter(self, queue: str) -> bool:
        return re.search(self.dead_letter_pattern, queue) is not None

    def documents(self) -> tuple["PolicyDocument", ...]:
        """The policies, quorum, classic, dead-letter: what the broker is told and read
        back against."""
        return (
            PolicyDocument(
                name=self.name,
                pattern=self.pattern,
                apply_to="quorum_queues",
                definition={
                    "consumer-timeout": self.consumer_timeout_ms,
                    "delivery-limit": self.delivery_limit,
                },
                priority=self.priority,
            ),
            PolicyDocument(
                name=f"{self.name}-classic",
                pattern=self.pattern,
                apply_to="classic_queues",
                definition={"consumer-timeout": self.consumer_timeout_ms},
                priority=self.priority,
            ),
            PolicyDocument(
                name=f"{self.name}-dead",
                # Both patterns, each matched anywhere in the name as `owns` and
                # `is_dead_letter` match them.
                pattern=f"^(?=.*(?:{self.dead_letter_pattern}))(?=.*(?:{self.pattern}))",
                apply_to="quorum_queues",
                definition={"consumer-timeout": self.consumer_timeout_ms},
                priority=self.priority + 1,
            ),
        )

    def expected_for(self, kind: str, queue: str = "") -> "PolicyDocument | None":
        """The policy a queue of this type should carry; None for a type no policy of
        vibey's applies to (a stream)."""
        quorum, classic, dead = self.documents()
        if kind == "quorum" and queue and self.is_dead_letter(queue):
            return dead
        return {"quorum": quorum, "classic": classic}.get(kind)

    def attachment_gaps(self, queues: Iterable[QueueAttachment]) -> tuple[str, ...]:
        """Every owned queue the broker says does NOT carry vibey's policy, and why: the
        only evidence a policy is in force is the queue reporting it (12.e). A queue the
        broker gives no type for is a gap -- its policy cannot be judged -- never a pass."""
        gaps: list[str] = []
        for queue in queues:
            if not self.owns(queue.queue):
                continue
            if queue.kind == "stream":
                continue
            expected = self.expected_for(queue.kind, queue.queue)
            if expected is None:
                gaps.append(f"{queue.queue}: queue type {queue.kind or 'unknown'!r} not judged")
                continue
            if queue.policy != expected.name:
                gaps.append(
                    f"{queue.queue} ({queue.kind}): carries {queue.policy or 'no policy'!r}, "
                    f"not {expected.name!r}"
                )
                continue
            missing = {
                key: value
                for key, value in expected.definition.items()
                if queue.effective.get(key) != value
            }
            if missing:
                gaps.append(f"{queue.queue} ({queue.kind}): effective policy lacks {missing}")
        return tuple(gaps)
