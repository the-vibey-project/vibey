# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.domain.engine.models.reap_action import ReapAction
from vibey.domain.engine.models.reap_condition import ReapCondition
from vibey.domain.engine.models.reap_source import ReapSource
from vibey.domain.engine.services.interfaces.reap_verdict_interface import ReapVerdictInterface


@dataclass(frozen=True, slots=True)
class ReapVerdict(ReapVerdictInterface):
    """One measured condition and what is done about it: what the ledger records."""

    subject: str
    queue: str
    condition: ReapCondition
    measured: float
    threshold: float
    unit: str
    action: ReapAction
    detail: dict[str, object] = field(default_factory=dict)
    source: ReapSource = ReapSource.BROKER
    episode: str = ""
    """What makes a sighting of the same condition on the same object a new one: the size
    of an unread dead-letter remainder, so its growth is recorded again (finding 10)."""

    @property
    def sighting(self) -> tuple[str, str, str, str, str]:
        """The key a sighting is recorded under, once, whichever process sees it."""
        return (self.source.value, self.queue, self.condition.value, self.subject, self.episode)

    def payload(self) -> dict[str, object]:
        """The ledger payload: object, condition, measured value, threshold, action."""
        body: dict[str, object] = {
            "object": self.subject,
            "queue": self.queue,
            "condition": self.condition.value,
            "measured": self.measured,
            "threshold": self.threshold,
            "unit": self.unit,
            "action": self.action.value,
            "source": self.source.value,
            "episode": self.episode,
        }
        if self.detail:
            body["detail"] = dict(self.detail)
        return body

    @classmethod
    def from_payload(cls, payload: Mapping[str, object]) -> "ReapVerdict":
        """The verdict a `QueueReaped` event recorded. Raises ValueError on a payload no
        vibey wrote; an event written before `source` and `episode` existed reads as a
        broker sighting with no episode."""
        try:
            detail = payload.get("detail", {})
            return cls(
                subject=str(payload["object"]),
                queue=str(payload["queue"]),
                condition=ReapCondition(str(payload["condition"])),
                measured=float(str(payload["measured"])),
                threshold=float(str(payload["threshold"])),
                unit=str(payload["unit"]),
                action=ReapAction(str(payload["action"])),
                detail=dict(detail) if isinstance(detail, Mapping) else {},
                source=ReapSource(str(payload.get("source", ReapSource.BROKER.value))),
                episode=str(payload.get("episode", "")),
            )
        except (KeyError, ValueError) as exc:
            raise ValueError(f"not a QueueReaped payload: {exc}") from exc

    def cleared(self) -> "ReapVerdict":
        """The record that closes this sighting: same key, nothing measured now."""
        return ReapVerdict(
            subject=self.subject,
            queue=self.queue,
            condition=self.condition,
            measured=0.0,
            threshold=self.threshold,
            unit=self.unit,
            action=ReapAction.CLEARED,
            source=self.source,
            episode=self.episode,
        )
