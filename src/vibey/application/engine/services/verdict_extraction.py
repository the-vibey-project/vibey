# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import uuid4

from vibey.application.engine.models.extracted_event import ExtractedEvent
from vibey.application.engine.models.extraction_result import ExtractionResult
from vibey.application.engine.models.open_item_kind import OpenItemKind
from vibey.application.engine.models.open_item_ref import OpenItemRef
from vibey.application.engine.services.interfaces.verdict_extraction_interface import (
    VerdictExtractionInterface,
)


class VerdictExtraction(VerdictExtractionInterface):
    """Structured-verdict extraction: a turn's JSON verdict (handoff-protocol.md
    §3.3) becomes closable ledger events with vibey-minted ids, deduplicated
    against currently-open items by normalized text so an agent restating an
    existing question across turns does not mint a second id."""

    _ID_PREFIX = {
        OpenItemKind.QUESTION: "q",
        OpenItemKind.DECISION: "d",
        OpenItemKind.ASSUMPTION: "a",
        OpenItemKind.FINDING: "f",
    }

    @staticmethod
    def normalize_text(text: str) -> str:
        """Lowercased, punctuation-stripped, whitespace-collapsed -- enough to
        catch an agent rewording the same question, not so aggressive that two
        different questions collide."""
        words = re.findall(r"\w+", text.lower())
        return " ".join(words)

    @staticmethod
    def _mint_id(kind: OpenItemKind) -> str:
        return f"{VerdictExtraction._ID_PREFIX[kind]}_{uuid4().hex[:8]}"

    @staticmethod
    def _find_open_match(
        text: str, kind: OpenItemKind, open_items: Sequence[OpenItemRef]
    ) -> OpenItemRef | None:
        target = VerdictExtraction.normalize_text(text)
        for item in open_items:
            if item.kind is kind and item.normalized == target:
                return item
        return None

    @staticmethod
    def extract_events(
        verdict: Mapping[str, object],
        *,
        open_items: Sequence[OpenItemRef],
        now: datetime,
    ) -> ExtractionResult:
        events: list[ExtractedEvent] = []
        reused: dict[str, str] = {}

        for question in VerdictExtraction._list_of_mappings(verdict.get("questions")):
            text = str(question.get("text", ""))
            existing = VerdictExtraction._find_open_match(text, OpenItemKind.QUESTION, open_items)
            if existing is not None:
                reused[text] = existing.item_id
                continue
            item_id = VerdictExtraction._mint_id(OpenItemKind.QUESTION)
            events.append(
                ExtractedEvent(
                    kind="QuestionAsked",
                    at=now,
                    payload={
                        "question_id": item_id,
                        "text": text,
                        "blocking": bool(question.get("blocking", False)),
                        "asked_of": question.get("asked_of", "user"),
                    },
                )
            )

        for decision in VerdictExtraction._list_of_mappings(verdict.get("decisions")):
            title = str(decision.get("title", ""))
            existing = VerdictExtraction._find_open_match(title, OpenItemKind.DECISION, open_items)
            if existing is not None:
                reused[title] = existing.item_id
                continue
            item_id = VerdictExtraction._mint_id(OpenItemKind.DECISION)
            events.append(
                ExtractedEvent(
                    kind="DecisionRecorded",
                    at=now,
                    payload={
                        "decision_id": item_id,
                        "title": title,
                        "choice": decision.get("choice", ""),
                        "rationale": decision.get("rationale", ""),
                        "alternatives": VerdictExtraction._as_list(
                            decision.get("alternatives", [])
                        ),
                    },
                )
            )

        for assumption in VerdictExtraction._list_of_mappings(verdict.get("assumptions")):
            text = str(assumption.get("text", ""))
            existing = VerdictExtraction._find_open_match(text, OpenItemKind.ASSUMPTION, open_items)
            if existing is not None:
                reused[text] = existing.item_id
                continue
            item_id = VerdictExtraction._mint_id(OpenItemKind.ASSUMPTION)
            events.append(
                ExtractedEvent(
                    kind="AssumptionStated",
                    at=now,
                    payload={
                        "assumption_id": item_id,
                        "text": text,
                        "confidence": assumption.get("confidence", "medium"),
                    },
                )
            )

        for artifact in VerdictExtraction._list_of_mappings(verdict.get("artifacts")):
            events.append(
                ExtractedEvent(
                    kind="ArtifactProduced",
                    at=now,
                    payload={
                        "artifact_id": f"art_{uuid4().hex[:8]}",
                        "kind": artifact.get("kind", ""),
                        "path": artifact.get("path", ""),
                    },
                )
            )

        events.append(
            ExtractedEvent(
                kind="VerdictRendered",
                at=now,
                payload={
                    "complete": bool(verdict.get("complete", False)),
                    "remaining_work": VerdictExtraction._as_list(verdict.get("remaining_work", [])),
                    "blocked_on": verdict.get("blocked_on"),
                    "summary": str(verdict.get("summary", "")),
                },
            )
        )

        return ExtractionResult(events=tuple(events), reused_ids=reused)

    @staticmethod
    def _list_of_mappings(value: object) -> list[Mapping[str, object]]:
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, Mapping)]

    @staticmethod
    def _as_list(value: object) -> list[object]:
        return list(value) if isinstance(value, list) else []
