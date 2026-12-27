# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.moderation_result import ModerationResult
from vibey.domain.engine.models.moderation_verdict import ModerationVerdict
from vibey.domain.engine.services.media import Media


@dataclass(frozen=True, slots=True)
class MediaAssetRecord:
    """The persisted evidence for one asset revision (plan 14.4: provider/model, output,
    moderation, cost). Immutable; a regeneration is a new revision, never an overwrite."""

    asset_id: str
    revision: int
    provider_id: str
    prompt_digest: str
    state: MediaAssetState
    operation_id: str = ""
    estimated_cost: float = 0.0
    spend_recorded: bool = False
    artifact_digest: str = ""
    artifact_path: str = ""
    moderation: ModerationResult | None = None
    detail: str = ""

    def to_data(self) -> dict[str, Any]:
        return {
            "asset_id": self.asset_id,
            "revision": self.revision,
            "provider_id": self.provider_id,
            "prompt_digest": self.prompt_digest,
            "state": self.state.value,
            "operation_id": self.operation_id,
            "estimated_cost": self.estimated_cost,
            "spend_recorded": self.spend_recorded,
            "artifact_digest": self.artifact_digest,
            "artifact_path": self.artifact_path,
            "moderation": (
                None
                if self.moderation is None
                else {"verdict": self.moderation.verdict.value, "reason": self.moderation.reason}
            ),
            "detail": self.detail,
        }

    @classmethod
    def from_data(cls, data: Mapping[str, Any]) -> "MediaAssetRecord":
        """Read a stored record; a key this version does not know is ignored, and one
        that is missing or malformed is a ``ValueError``, never a guess."""
        try:
            moderation = data.get("moderation")
            return cls(
                asset_id=str(data["asset_id"]),
                revision=Media._whole(data["revision"]),
                provider_id=str(data["provider_id"]),
                prompt_digest=str(data["prompt_digest"]),
                state=MediaAssetState(str(data["state"])),
                operation_id=str(data.get("operation_id", "")),
                estimated_cost=float(data.get("estimated_cost", 0.0)),
                spend_recorded=bool(data.get("spend_recorded", False)),
                artifact_digest=str(data.get("artifact_digest", "")),
                artifact_path=str(data.get("artifact_path", "")),
                moderation=(
                    None
                    if moderation is None
                    else ModerationResult(
                        ModerationVerdict(str(moderation["verdict"])),
                        str(moderation.get("reason", "")),
                    )
                ),
                detail=str(data.get("detail", "")),
            )
        except (KeyError, TypeError) as exc:
            raise ValueError(f"unreadable media asset record: {exc!r}") from exc
