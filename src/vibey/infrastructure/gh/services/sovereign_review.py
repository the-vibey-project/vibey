# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from vibey.infrastructure.gh.models.chunk_too_large import ChunkTooLarge
from vibey.infrastructure.gh.models.diff_part import DiffPart
from vibey.infrastructure.gh.models.review_refused import ReviewRefused
from vibey.infrastructure.gh.models.review_report import ReviewReport
from vibey.infrastructure.gh.services.interfaces.context_sizer_interface import (
    ContextSizerInterface,
)
from vibey.infrastructure.gh.services.interfaces.diff_chunker_interface import DiffChunkerInterface
from vibey.infrastructure.gh.services.interfaces.request_deadline_interface import (
    RequestDeadlineInterface,
)
from vibey.infrastructure.gh.services.interfaces.request_log_interface import RequestLogInterface
from vibey.infrastructure.gh.services.interfaces.slot_wait_interface import SlotWaitInterface
from vibey.infrastructure.gh.services.interfaces.sovereign_review_interface import (
    SovereignReviewInterface,
)
from vibey.infrastructure.gh.services.interfaces.transport_retry_interface import (
    TransportRetryInterface,
)
from vibey.infrastructure.gh.services.interfaces.whole_review_interface import WholeReviewInterface
from vibey.infrastructure.gh.services.local_review import LocalReview
from vibey.infrastructure.gh.services.review_outcome import ReviewOutcome
from vibey.infrastructure.gh.services.transport_retry import TransportRetry

type Parts = Sequence[DiffPart]


@dataclass(frozen=True)
class SovereignReview(SovereignReviewInterface):
    """One review of one diff: in a single request when it fits, in bounded parts when not.

    #1238's review gave no verdict -- "the diff (~57195 tokens) exceeds the sovereign
    model's window (65536 tokens)" -- and so did every other large pull request: each went
    to a human. A diff that does not fit one request is now reviewed in parts
    (`DiffChunker`), each sent through the same `SizedChat` -- the server told to refuse
    rather than cut, both check codes echoed per part, a part too large alone refused -- and
    composed conservatively (`compose`): any finding or failed judgment in any part fails
    the whole, and a pass needs every part to pass. A piece of an added hunk split between
    lines (`AddedHunkSplitter`) is a part like any other, held to all of that.

    Bounded: at most `max_chunks` parts. With `max_chunks` 1 nothing is chunked and the
    review is exactly the single request it always was. A whole review (`whole`) chunks only
    when every declared document can be shown in full beside every part; when the documents
    are cut by their own declared limit, or leave no room, it is the single request with
    its documents trimmed, exactly as before -- a verdict that then claims the diff half
    alone and asks a human for the rest.

    `sources` are the reference files (`SourceContext`), by repository path. Only those of
    files the diff changes are shown -- to a part, only those of the files that part
    carries -- and only in what is left once the diff and the documents are counted, never
    more than `max_source_chars`: they never shrink a part or push a document out. Without
    sources every request is exactly what it was before they existed.
    """

    base_url: str
    model: str
    max_chars: int
    timeout: int
    sizer: ContextSizerInterface
    max_chunks: int = 1
    retry: TransportRetryInterface = field(default_factory=TransportRetry)
    whole: WholeReviewInterface | None = None
    documents: Mapping[str, str] = field(default_factory=dict)
    max_document_chars: int = 120000
    think: str = ""
    chunker: DiffChunkerInterface = field(default_factory=lambda: LocalReview.diff_chunker())
    sources: Mapping[str, str] = field(default_factory=dict)
    max_source_chars: int = 60000
    # Each request's deadline scaled with its size, and the wait for the model to come free
    # before it is sent. None for either keeps how a request was sent before they existed:
    # at once, on the fixed `timeout`.
    deadline: RequestDeadlineInterface | None = None
    slot: SlotWaitInterface | None = None
    # Where each request is recorded, by part and attempt, with how long it took; None
    # records nothing. Either way, nothing it decides changes.
    log: RequestLogInterface | None = None
    # Sends each request (`urllib.request.urlopen` without one), and the one-request function
    # a part is asked with (`LocalReview.call_ollama` without one).
    opener: Callable[..., Any] | None = None
    call: Callable[..., dict[str, Any]] | None = None

    def fit_sources(
        self,
        diff: str,
        sources: Mapping[str, str],
        *,
        documents: Mapping[str, str],
        cut: Sequence[str] = (),
        dropped: Sequence[str] = (),
        part: tuple[int, int] | None = None,
    ) -> tuple[dict[str, str], list[str], list[str]]:
        """`sources` trimmed to what one request leaves once everything else it sends is
        counted -- `diff`, `documents` (already fitted, with `cut` and `dropped`), the part
        note -- and never past `max_source_chars`: `(kept, cut, dropped)`, the smallest
        kept whole and the rest sharing what is left, each cut to its head and the lines
        around the changes `diff` makes to it. Counted as sent, check codes included, so a request with its sources
        fitted is never then refused for not fitting.

        When the request has no room even for the rules and the note, it is sent with no
        word of sources at all -- `({}, [], [])` -- since a model shown none needs none of
        their rules; the verdict still names every one as not shown (`seen`)."""
        if not sources:
            return {}, [], []
        payload = LocalReview.review_payload(
            self.model,
            diff,
            self.max_chars,
            whole=self.whole,
            documents=documents,
            cut=cut,
            dropped=dropped,
            think=self.think,
            part=part,
        )
        size = LocalReview.sized_chat().size(payload)
        overhead = LocalReview.source_context().overhead(list(sources))
        if self.sizer.room_chars(size) < overhead:
            return {}, [], []
        budget = min(self.max_source_chars, self.sizer.room_chars(size + overhead))
        return LocalReview.source_context().trim(
            sources, budget, LocalReview.source_context().changed(diff)
        )

    @staticmethod
    def seen(
        sources: Mapping[str, str], kept: Mapping[str, str], cut: Sequence[str]
    ) -> dict[str, list[str]]:
        """What a request was shown of `sources`, for the verdict's words: every one it was
        not shown is named as left out, whether or not the prompt had room to say so."""
        return {
            "sources": list(kept),
            "sources_cut": list(cut),
            "sources_dropped": [name for name in sources if name not in kept],
        }

    def room(self, documents: Mapping[str, str], *, part: bool) -> int:
        """How many characters of diff one request can carry beside everything else it
        sends: the instructions, the schema, the check codes, `documents` and -- for a part
        -- the part note at its longest. The diff half is never shown more than `max_chars`."""
        payload = LocalReview.review_payload(
            self.model,
            "",
            self.max_chars,
            whole=self.whole,
            documents=documents,
            think=self.think,
            part=(self.max_chunks, self.max_chunks) if part else None,
        )
        room = self.sizer.room_chars(LocalReview.sized_chat().size(payload))
        return room if self.whole is not None else min(room, self.max_chars)

    def run(self, diff: str) -> tuple[dict[str, Any], dict[str, Any], ReviewReport]:
        """`(verdict, shown, report)`: `shown` says what a whole review was shown -- `kept`,
        `cut` and `dropped` -- and which reference sources any review was shown, cut short
        or left out (`sources`, `sources_cut`, `sources_dropped`), for the verdict's
        labelling."""
        # Only the files this diff changes, in the diff's order: the last gives way first.
        sources = LocalReview.source_context().select(
            self.sources, [path for path, _ in self.chunker.sections(diff) if path]
        )
        declared: Mapping[str, str] = {}
        documents_whole = True
        if self.whole is not None:
            declared, cut, dropped = self.whole.trim(self.documents, self.max_document_chars)
            documents_whole = not cut and not dropped
        if len(diff) > self.room(declared, part=False) and self.max_chunks > 1:
            planned = self.plan(diff, declared) if documents_whole else None
            if planned is not None:
                verdict, report, seen = self._chunked(planned, declared, sources)
                return verdict, {"kept": dict(declared), "cut": [], "dropped": [], **seen}, report
        kept: dict[str, str] = {}
        cut, dropped = [], []
        if self.whole is not None:
            kept, cut, dropped = self.whole.fit(
                diff, self.documents, self.max_document_chars, self.sizer
            )
        # After the documents, in what they leave: a document is the contract, a source
        # only reference, so a source never pushes a document out.
        shown, shown_cut, shown_dropped = self.fit_sources(
            diff, sources, documents=kept, cut=cut, dropped=dropped
        )
        if self.log is not None:
            self.log.part(1, 1)
        verdict, attempts = self.retry.run(
            functools.partial(
                self.call or LocalReview.call_ollama,
                self.base_url,
                self.model,
                diff,
                self.max_chars,
                self.timeout,
                sizer=self.sizer,
                whole=self.whole,
                documents=kept,
                cut=cut,
                dropped=dropped,
                think=self.think,
                sources=shown,
                sources_cut=shown_cut,
                sources_dropped=shown_dropped,
                deadline=self.deadline,
                slot=self.slot,
                log=self.log,
                opener=self.opener,
            )
        )
        return (
            verdict,
            {"kept": kept, "cut": cut, "dropped": dropped, **self.seen(sources, shown, shown_cut)},
            ReviewReport(1, attempts),
        )

    def plan(self, diff: str, documents: Mapping[str, str]) -> Parts | None:
        """The parts to review, or None when chunking cannot help and the single request --
        refused in its own words, or with its documents trimmed and said so -- is the more
        honest answer. Raises `ReviewRefused` when neither can review the diff."""
        budget = self.room(documents, part=True)
        try:
            if budget < 1:
                raise ChunkTooLarge(
                    "the instructions and the declared documents leave no room for any of the"
                    f" diff in a {self.sizer.window}-token window",
                    whole=True,
                )
            parts = self.chunker.chunks(diff, budget)
            if len(parts) > self.max_chunks:
                raise ReviewRefused(
                    f"the diff ({len(diff)} characters) needs {len(parts)} parts of at most"
                    f" {budget} characters to be reviewed whole, and max_chunks allows"
                    f" {self.max_chunks}{self._split_note(parts)}",
                    code=ReviewOutcome.CHUNK_BUDGET_EXCEEDED,
                )
        except ReviewRefused as refused:
            # A diff with nothing to split at is refused by the single request itself, in
            # the words it has always used; a whole review whose diff fits alone is better
            # answered by that request, which says which documents it left out.
            if getattr(refused, "whole", False) or self._fits_alone(diff):
                return None
            raise
        return parts

    @staticmethod
    def _split_note(parts: Sequence[DiffPart]) -> str:
        """Why there are that many parts, when added hunks split between lines are part of
        the reason: how many parts carry a piece of one, and of which files."""
        split = list(dict.fromkeys(path for part in parts for path in part.split))
        if not split:
            return ""
        carrying = sum(1 for part in parts if part.split)
        return (
            f" ({carrying} of those parts carry pieces of an added hunk of {', '.join(split)},"
            " split between lines because it is larger than one part)"
        )

    def _fits_alone(self, diff: str) -> bool:
        return self.whole is not None and len(diff) <= self.room({}, part=False)

    def _chunked(
        self,
        parts: Sequence[DiffPart],
        documents: Mapping[str, str],
        sources: Mapping[str, str],
    ) -> tuple[dict[str, Any], ReviewReport, dict[str, list[str]]]:
        answers: list[dict[str, Any]] = []
        attempts = 0
        count = len(parts)
        # What each part was shown of the sources of the files it carries -- and only of
        # those: a part judges its own hunks, so another part's files are not its context.
        seen: list[dict[str, list[str]]] = []
        for index, part in enumerate(parts, 1):
            own = LocalReview.source_context().select(sources, part.paths)
            shown, shown_cut, shown_dropped = self.fit_sources(
                part.text, own, documents=documents, part=(index, count)
            )
            seen.append(self.seen(own, shown, shown_cut))
            if self.log is not None:
                self.log.part(index, count)
            ask = functools.partial(
                self.call or LocalReview.call_ollama,
                self.base_url,
                self.model,
                part.text,
                self.max_chars,
                self.timeout,
                sizer=self.sizer,
                whole=self.whole,
                documents=documents,
                think=self.think,
                part=(index, count),
                sources=shown,
                sources_cut=shown_cut,
                sources_dropped=shown_dropped,
                deadline=self.deadline,
                slot=self.slot,
                log=self.log,
                opener=self.opener,
            )
            try:
                answer, took = self.retry.run(ask)
            except ReviewRefused as refused:
                where = ", ".join(part.paths) or "the diff"
                raise ReviewRefused(
                    f"part {index} of {count} ({where}): {refused}",
                    code=refused.code,
                    parts=count,
                    attempts=attempts + max(refused.attempts, 1),
                ) from refused
            attempts += took
            answers.append(answer)
        composed = self.compose(parts, answers)
        if sources:
            # Recorded per part only when there were sources to show, so a review without
            # them records exactly what it always did.
            for record, said in zip(composed["review_parts"], seen, strict=True):
                record.update(said)
        # For the verdict's words: every source any part was shown, any part had cut short,
        # and the ones no part was shown at all.
        everywhere = list(dict.fromkeys(name for said in seen for name in said["sources"]))
        summary = {
            "sources": everywhere,
            "sources_cut": list(
                dict.fromkeys(name for said in seen for name in said["sources_cut"])
            ),
            "sources_dropped": list(
                dict.fromkeys(
                    name
                    for said in seen
                    for name in said["sources_dropped"]
                    if name not in everywhere
                )
            ),
        }
        return composed, ReviewReport(parts=count, attempts=attempts), summary

    def compose(
        self, parts: Sequence[DiffPart], answers: Sequence[Mapping[str, Any]]
    ) -> dict[str, Any]:
        """One verdict from every part's, conservatively: a boolean holds only when it is
        exactly `true` in every part, lists are joined in order, and each part's text is kept
        under its own number. So any finding, and any judgment any part failed, fails the
        whole. `review_parts` records what each part carried and answered."""
        schema = self.whole.schema() if self.whole is not None else LocalReview.REVIEW_SCHEMA
        properties = schema.get("properties")
        count = len(parts)
        composed: dict[str, Any] = {}
        for name, shape in (properties if isinstance(properties, Mapping) else {}).items():
            kind = shape.get("type") if isinstance(shape, Mapping) else None
            if kind == "boolean":
                composed[name] = all(answer.get(name) is True for answer in answers)
            elif kind == "array":
                composed[name] = [
                    item
                    for answer in answers
                    if isinstance(answer.get(name), list)
                    for item in answer[name]
                ]
            else:
                composed[name] = " ".join(
                    f"(part {index} of {count}) {str(answer.get(name, '')).strip()}"
                    for index, answer in enumerate(answers, 1)
                )
        composed["review_parts"] = [
            {
                "part": index,
                "of": count,
                "paths": list(part.paths),
                "split": list(part.split),
                "chars": len(part.text),
                "passed": answer.get("pass") is True,
                "findings": len(answer.get("findings") or []),
            }
            for index, (part, answer) in enumerate(zip(parts, answers, strict=True), 1)
        ]
        return composed
