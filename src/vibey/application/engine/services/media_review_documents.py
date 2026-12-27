# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The text of the visual stage's review artifacts (plan section 14.5): one preview per
asset revision, the gallery a person reviews, and ``visual-review.md``, the decisions.

Markdown with no model in the loop: every line is a fact the asset record or a decision
already holds, so a preview can never claim more than the evidence says.
"""

from collections.abc import Mapping, Sequence

from vibey.application.engine.services.interfaces.media_review_documents_interface import (
    MediaReviewDocumentsInterface,
)
from vibey.domain.engine.models.media_asset_record import MediaAssetRecord
from vibey.domain.engine.models.media_asset_state import MediaAssetState
from vibey.domain.engine.models.media_manifest_entry import MediaManifestEntry
from vibey.domain.engine.services.asset_status import AssetStatus


class MediaReviewDocuments(MediaReviewDocumentsInterface):
    @staticmethod
    def asset_preview(entry: MediaManifestEntry, record: MediaAssetRecord) -> str:
        lines = [
            f"# {record.asset_id} - revision {record.revision}",
            "",
            f"- Modality: {entry.modality.value}",
            f"- State: {record.state.value}",
            f"- Provider: {record.provider_id}",
            f"- Estimated cost: ${record.estimated_cost:.2f}",
            f"- Prompt digest: `{record.prompt_digest}`",
        ]
        if record.state is MediaAssetState.READY:
            lines += [f"- File: [{record.artifact_path}](/{record.artifact_path})"]
            lines += [f"- Digest: `{record.artifact_digest}`"]
        if record.moderation is not None:
            reason = f" ({record.moderation.reason})" if record.moderation.reason else ""
            lines += [f"- Moderation: {record.moderation.verdict.value}{reason}"]
        if record.state is MediaAssetState.FAILED:
            lines += [f"- Failure: {record.detail}"]
        lines += ["", "## Description (from the media manifest)", "", entry.prompt, ""]
        return "\n".join(lines)

    @staticmethod
    def gallery(statuses: Sequence[AssetStatus], manifest: Mapping[str, MediaManifestEntry]) -> str:
        lines = ["# Visual review gallery", ""]
        for status in statuses:
            entry = manifest[status.asset_id]
            lines.append(
                f"- **{status.asset_id}** ({entry.modality.value}), revision {status.revision}: "
                f"{status.location} - [details]({status.asset_id}.md)"
            )
        lines.append("")
        return "\n".join(lines)

    @staticmethod
    def decisions(statuses: Sequence[AssetStatus]) -> str:
        lines = ["# Visual review", ""]
        for status in statuses:
            decision = status.decision
            if decision is None:
                lines.append(f"- **{status.asset_id}**: undecided")
                continue
            note = f" - {decision.feedback}" if decision.feedback else ""
            lines.append(
                f"- **{status.asset_id}** revision {decision.revision}: "
                f"{decision.decision.value}{note}"
            )
        lines.append("")
        return "\n".join(lines)
