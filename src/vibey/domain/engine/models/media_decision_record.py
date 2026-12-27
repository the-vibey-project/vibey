# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.asset_decision import AssetDecision


@dataclass(frozen=True, slots=True)
class MediaDecisionRecord:
    """One person's decision about one revision of one asset."""

    asset_id: str
    revision: int
    decision: AssetDecision
    feedback: str = ""

    def to_data(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "revision": self.revision,
            "decision": self.decision.value,
            "feedback": self.feedback,
        }

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "MediaDecisionRecord":
        """A stored decision; a missing or malformed field is a ``ValueError``, never a guess."""
        try:
            revision = data["revision"]
            if type(revision) is not int:
                raise ValueError(f"expected a whole number, got {revision!r}")
            return cls(
                asset_id=str(data["asset_id"]),
                revision=revision,
                decision=AssetDecision(str(data["decision"])),
                feedback=str(data.get("feedback", "")),
            )
        except (KeyError, TypeError) as exc:
            raise ValueError(f"unreadable media decision record: {exc!r}") from exc
