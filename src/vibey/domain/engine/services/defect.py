# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
import re
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.services.interfaces.defect_interface import DefectInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.defect_answer_policy import DefectAnswerPolicy
    from vibey.domain.engine.services.failure_normalizer import FailureNormalizer
    from vibey.domain.engine.services.repeated_failure_policy import RepeatedFailurePolicy


class Defect(DefectInterface):
    """Telling a defect from bad luck: when a job's failures are all the same one.

    An exhausted job used to park on a gate offering more attempts whatever it had failed
    with. When every recent failure is the same failure, more attempts cannot change the
    outcome -- the operator granted attempts six times on two jobs that failed identically
    each time. So each failure is reduced to a **signature**: its class and its detail with
    the parts that differ between two runs of the same fault -- ids, timestamps, durations,
    addresses, temporary paths, attempt counters -- replaced by placeholders, then hashed.
    When the last K signatures are one signature (`RepeatedFailurePolicy`), the job is a
    **defect**, and the worker raises a `defect` gate that offers no grant.

    Pure: text in, verdicts out. The worker records each failure's signature on the ledger
    (`JobFailed`) and reads the last K back; the decision is made here.
    """

    DEFAULT_IDENTICAL_FAILURES: Final = 3

    """How many consecutive identical failures make a defect when `[queue.defect]` says
nothing: two could be a coincidence, three is a pattern."""

    MIN_IDENTICAL_FAILURES: Final = 2

    """One failure is always identical to itself, so the smallest meaningful run is two."""

    EXCERPT_LENGTH: Final = 240

    """How much of a normalized detail a signature carries for a person to read."""

    DEFECT_REQUEUE: Final = "requeue"

    DEFECT_ABANDON: Final = "abandon"

    DEFECT_OPTIONS: Final = (DEFECT_REQUEUE, DEFECT_ABANDON)

    """A defect gate's answers: run the job once more after a fix has landed, or stop it."""

    _RULES: Final[tuple[tuple[re.Pattern[str], str], ...]] = (
        (
            re.compile(
                r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
            ),
            "<uuid>",
        ),
        (
            re.compile(
                r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?"
                r"(?:Z|[+-]\d{2}:?\d{2})?)?"
            ),
            "<time>",
        ),
        (re.compile(r"\b\d{1,2}:\d{2}:\d{2}(?:[.,]\d+)?\b"), "<time>"),
        (re.compile(r"\b0x[0-9a-fA-F]+\b"), "<addr>"),
        (re.compile(r"(?:/private)?/(?:tmp|var/folders)/\S+"), "<tmp>"),
        (
            re.compile(
                r"\b\d+(?:\.\d+)?\s?(?:ms|us|µs|ns|s|secs?|seconds?|mins?|minutes?|h|hrs?|hours?)\b"
            ),
            "<duration>",
        ),
        (
            re.compile(
                r"\b(attempts?|retry|retries|tries|try|round|rounds|pass)\s*#?\s*\d+"
                r"(?:\s*(?:/|of)\s*\d+)?",
                re.IGNORECASE,
            ),
            r"\1 <n>",
        ),
        (re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{7,}\b"), "<hex>"),
        (re.compile(r"\b\d{5,}\b"), "<n>"),
        (re.compile(r"\s+"), " "),
    )

    """Applied in order. Ids before timestamps before numbers, so a UUID's digit runs are not
read as a number first; whitespace last, so a placeholder never glues two words together."""

    @classmethod
    @functools.cache
    def failure_normalizer(cls) -> FailureNormalizer:
        from vibey.domain.engine.services.failure_normalizer import FailureNormalizer

        return FailureNormalizer()

    """The normalizer every recorder and reader shares."""

    @classmethod
    @functools.cache
    def repeated_failure_policy(cls) -> RepeatedFailurePolicy:
        from vibey.domain.engine.services.repeated_failure_policy import RepeatedFailurePolicy

        return RepeatedFailurePolicy()

    @classmethod
    @functools.cache
    def defect_answers(cls) -> DefectAnswerPolicy:
        from vibey.domain.engine.services.defect_answer_policy import DefectAnswerPolicy

        return DefectAnswerPolicy()
