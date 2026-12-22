# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from collections.abc import Callable
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.review_outcome_interface import (
    ReviewOutcomeInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.outcome_vocabulary import OutcomeVocabulary


class ReviewOutcome(ReviewOutcomeInterface):
    """Why a pull request's review produced a verdict, or did not -- recorded, then counted.

    An audit of 150 runs of the review workflow found the gate published 10 successes, 46
    failures and 75 skips, and the sovereign diff review ran 16 times. Why, nobody could say
    without opening each run: the reasons existed only as prose -- "the diff (~57195 tokens)
    exceeds the sovereign model's window", "local model unreachable or timed out" -- worded
    where they happened and recorded nowhere a program could read.

    So every run now leaves a record in a small, CLOSED vocabulary:

    - `lane`: what the evaluation decided about who reviews this head (`LANES`).
    - `code`: why there is a verdict, or why there is none (`CODES`). A code outside the
      vocabulary is a malformed record, never a new category invented on the fly.
    - `verdict`: `pass`, `fail`, or `none`.

    Two records per run, each an artifact of the run: the evaluation's (`pr-review-lane`),
    which is all there is when the gate never runs -- scans still pending, a merge conflict --
    and the gate's (`pr-review-outcome`), which supersedes it. The gate also writes its record
    into the check run's `output.text`, so it is readable beside the verdict it explains.

    `ReviewOutcomeReader` is the read-only half: it lists the last runs of the workflow and
    tabulates their records. It never writes. A run whose record expired, could not be
    downloaded, or is not well formed is counted as exactly that -- a figure over an unknown
    subset is not evidence (sub-doctrine 10.g) -- and the table states its object, its source,
    the span of runs it covers and when it was read (sub-doctrine 10.f).
    """

    LANE_SCHEMA = "vibey-gh.review-lane/1"

    OUTCOME_SCHEMA = "vibey-gh.review-outcome/1"

    LOCAL_SCHEMA = "vibey-gh.local-review/1"

    LANE_ARTIFACT = "pr-review-lane"

    OUTCOME_ARTIFACT = "pr-review-outcome"

    RECORD_FILE = "record.json"

    PR_AF = "pr_af"

    SOVEREIGN_WHOLE = "sovereign_whole"

    SOVEREIGN_CARRIES = "sovereign_carries"

    SOVEREIGN_RESERVE = "sovereign_reserve"

    PAID_ONLY = "paid_only"

    NO_LANE = "none"

    LANES: dict[str, str] = {
        PR_AF: "pr-af, the declared default reviewer, answers the exact-head review",
        SOVEREIGN_WHOLE: "no paid review is declared (8.b); the sovereign lane answers the whole review",
        SOVEREIGN_CARRIES: "the sovereign lane carries the diff half; the paid lane answers the rest",
        SOVEREIGN_RESERVE: "the paid lane reviews; the sovereign verdict is held in reserve",
        PAID_ONLY: "the paid lane reviews alone; the sovereign lane was not offered",
        NO_LANE: "no automated reviewer was offered this head",
    }

    PASS = "pass"

    FAIL = "fail"

    NO_VERDICT = "none"

    VERDICTS = (PASS, FAIL, NO_VERDICT)

    REVIEWED = "reviewed"

    NO_PULL_REQUEST = "no_pull_request"

    SCANS_PENDING = "scans_pending"

    SCANS_FAILING = "scans_failing"

    BLOCKED = "blocked"

    MERGE_CONFLICT = "merge_conflict"

    PAID_LANE_DECLARED_OFF = "paid_lane_declared_off"

    FORK_HEAD = "fork_head"

    UNTRUSTED_AUTHOR = "untrusted_author"

    PAID_FIRST = "paid_first"

    LANE_DISABLED = "lane_disabled"

    LANE_NOT_READY = "lane_not_ready"

    GATE_NOT_REACHED = "gate_not_reached"

    TOOLING_UNAVAILABLE = "tooling_unavailable"

    DIFF_UNAVAILABLE = "diff_unavailable"

    HEAD_MOVED = "head_moved"

    DOCUMENTS_UNAVAILABLE = "documents_unavailable"

    EMPTY_DIFF = "empty_diff"

    DIFF_EXCEEDS_LIMIT = "diff_exceeds_limit"

    DIFF_EXCEEDS_WINDOW = "diff_exceeds_window"

    CHUNK_BUDGET_EXCEEDED = "chunk_budget_exceeded"

    MODEL_UNREACHABLE = "model_unreachable"

    MODEL_TIMEOUT = "model_timeout"

    MODEL_BUSY = "model_busy"

    MODEL_REFUSED = "model_refused"

    PROMPT_TRUNCATED = "prompt_truncated"

    ANSWER_INCOMPLETE = "answer_incomplete"

    ANSWER_UNUSABLE = "answer_unusable"

    RECORD_FAILED = "record_failed"

    PAID_REVIEW_REFUSED = "paid_review_refused"
    PAID_REVIEW_NO_ANSWER = "paid_review_no_answer"

    PAID_REVIEW_NO_VERDICT = "paid_review_no_verdict"

    JOB_FAILED = "job_failed"

    UNKNOWN = "unknown"

    CODES: dict[str, str] = {
        REVIEWED: "a verdict was produced for the exact head",
        NO_PULL_REQUEST: "the run was not associated with an open pull request",
        SCANS_PENDING: "the exact head's scans had not settled, so no review was due yet",
        SCANS_FAILING: "completed checks were failing, and a bounded paid repair was due",
        BLOCKED: "automation was blocked pending operator action",
        MERGE_CONFLICT: "the head conflicts with its base, and a paid resolution was due",
        PAID_LANE_DECLARED_OFF: "the work needs a paid lane, and none is declared (8.b)",
        FORK_HEAD: "the head is in a fork, which never reaches the self-hosted sovereign runner",
        UNTRUSTED_AUTHOR: "the author is not trusted, and the sovereign lane reviews trusted authors only",
        PAID_FIRST: "the repository asks the paid reviewer first, and its credential is defined",
        LANE_DISABLED: "the sovereign lane is switched off ([pr_automation.fallback] enabled = false)",
        LANE_NOT_READY: "the sovereign runner's heartbeat was missing or stale",
        GATE_NOT_REACHED: "the evaluation ran, but the run ended before the gate recorded an outcome",
        TOOLING_UNAVAILABLE: "the tooling could not be installed on the self-hosted runner",
        DIFF_UNAVAILABLE: "the exact-head diff could not be fetched",
        HEAD_MOVED: "the pull request's head moved while its diff was fetched",
        DOCUMENTS_UNAVAILABLE: "the documents the whole review judges could not be fetched",
        EMPTY_DIFF: "the fetched diff was empty, which is a fetch failure, not an approvable change",
        DIFF_EXCEEDS_LIMIT: "the diff is past max_diff_chars and could not be split to fit it",
        DIFF_EXCEEDS_WINDOW: "one indivisible part of the diff is too large for the model's window",
        CHUNK_BUDGET_EXCEEDED: "the diff needs more chunks than max_chunks allows",
        MODEL_UNREACHABLE: "the local model could not be reached, retries included",
        MODEL_TIMEOUT: "the local model did not answer in time, retries included",
        MODEL_BUSY: "the local model was serving other work and did not come free in time",
        MODEL_REFUSED: "the model server refused the request",
        PROMPT_TRUNCATED: "the model may not have read the whole prompt",
        ANSWER_INCOMPLETE: "the model's answer was not a complete verdict",
        ANSWER_UNUSABLE: "the model's answer was not a verdict at all",
        RECORD_FAILED: "a verdict was produced but could not be recorded as the review",
        PAID_REVIEW_REFUSED: "the paid review call was refused, and no fallback verdict stood in",
        PAID_REVIEW_NO_ANSWER: "the paid reviewer ran but gave no answer, and no fallback stood in",
        PAID_REVIEW_NO_VERDICT: "the paid review returned no verdict, and no fallback verdict stood in",
        JOB_FAILED: "the review job failed before any reason could be named",
        UNKNOWN: "a reason was expected and none could be read",
    }

    SOURCE_GATE = "gate"

    SOURCE_EVALUATE = "evaluate"

    SOURCE_NONE = "none"

    SOURCE_EXPIRED = "expired"

    SOURCE_UNREADABLE = "unreadable"

    SOURCE_IN_PROGRESS = "in_progress"

    SOURCES = (
        SOURCE_GATE,
        SOURCE_EVALUATE,
        SOURCE_NONE,
        SOURCE_EXPIRED,
        SOURCE_UNREADABLE,
        SOURCE_IN_PROGRESS,
    )

    _REQUIRED = ("schema", "lane", "code", "verdict")

    _SCHEMA_BY_ARTIFACT = {OUTCOME_ARTIFACT: OUTCOME_SCHEMA, LANE_ARTIFACT: LANE_SCHEMA}

    @classmethod
    @functools.cache
    def review_outcomes(cls) -> OutcomeVocabulary:
        from vibey.infrastructure.gh.services.outcome_vocabulary import OutcomeVocabulary

        return OutcomeVocabulary()

    Clock = Callable[[], float]
