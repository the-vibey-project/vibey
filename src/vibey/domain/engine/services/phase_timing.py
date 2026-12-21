# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.interfaces.phase_timing_interface import PhaseTimingInterface
from vibey.domain.engine.services.ledger_spend_rule import LedgerSpendRule
from vibey.domain.engine.services.phase_spend import PhaseSpend

if TYPE_CHECKING:
    from vibey.domain.engine.services.phase_distribution_projection import (
        PhaseDistributionProjection,
    )
    from vibey.domain.engine.services.phase_timing_projection import PhaseTimingProjection


class PhaseTiming(PhaseTimingInterface):
    """Phase timing: the measured history any honest estimator needs (issue #88).

    Issue #88 asks for time-and-cost-to-launch predictions "derived from the
    conductor's own historical phase timings, not vibes". This is the first half
    of that: a pure projection that reads one project's ledger and reports, for
    every stay in every phase, when it was entered, when it was left, how long it
    took, and what it spent. It predicts nothing. A later ``vibey forecast`` slice
    consumes it.

    **Boundaries.** A visit is opened by a ``PhaseTransitioned`` event and closed
    by the next one. ``infrastructure/db/project_repository.py`` writes exactly one
    per settled move, filed under the phase and cycle the project moved INTO, so
    the event's own ``phase``/``cycle`` name the visit it opens. If the range does
    not begin with a transition, the first event opens a visit in its own
    ``(cycle, phase)`` whose entry was never observed; its duration is a lower
    bound and it is never ``measured``. A visit into DONE or ABANDONED stays open
    unless the ledger records a move out of it, which is what those phases mean.

    **Order is ``seq``, never ``produced_at``.** ``seq`` is assigned by the
    database and totally orders a project's events; ``produced_at`` is supplied by
    whoever wrote the event (migration 0009), and ``PhaseTransitioned`` in
    particular carries database time while other kinds carry a handler's Clock
    (see ``PhaseTransitionedDraftBuilder``). The two need not agree. So the
    boundaries and their order come from ``seq`` alone, and ``produced_at`` is used
    only to measure the distance between two boundaries ``seq`` has already fixed.

    **When the clocks disagree with ``seq``** -- a transition whose recorded
    ``produced_at`` is earlier than the one before it -- the visit between them
    reports a ``duration`` of zero and ``clock_skewed=True``, and its raw
    ``entered_at``/``left_at`` are kept exactly as recorded. Zero rather than the
    negative difference, because ``seq`` proves the visit ended after it began and
    a negative length is not a length. Zero rather than None, because the visit
    did happen and still owns its spend, and a None would read as "still open".
    The flag is what keeps the zero honest: a skewed visit is never ``measured``,
    so an estimator that takes only measured visits never trains on a clamped
    number. The cost is that the next visit, whose entry is that same early
    timestamp, reads longer than it was -- the skew moves time between neighbours
    rather than destroying it, so the durations of a closed run still telescope to
    at least its wall-clock span.

    **Spend** is attributed by the event's own ``(cycle, phase)`` tag to the most
    recent visit with that tag opened at or before the event's ``seq`` -- not by
    position -- so a turn a BUILD job reports after the project has already moved
    to REVIEW is still BUILD's money. Spend whose tag names no visit opened by then
    lands in ``unattributed`` instead of being dropped, so the visits plus the
    unattributed rows always account for every dollar the ledger holds.

    The rule for what counts as spend is ``LedgerSpendRule``, and it is the one
    rule every reader of spend shares: ``TurnCompleted`` contributes its numeric
    ``cost_usd``, ``BudgetSpent`` its numeric ``dollars`` and integer ``turns``,
    anything non-numeric contributes zero. It lives in ``domain/`` because both
    layers need it and ``domain/`` may not import upward.
    ``application/budget_source.py``'s ``LedgerBudgetSource`` -- the budget brake
    -- sums it per cycle, and ``application/engine_selection.py``'s
    ``SpendMeteringLedger`` applies it to the engine events a BUILD job records,
    so the per-engine figure on the engine health record and the brake's cycle
    total come from the same rule (issue #209). ``tests/domain/test_phase_timing.py``
    still pins this projection to the brake's totals per cycle.

    ``bool`` is not a number here, although ``isinstance(True, int)`` holds in
    Python: a payload's ``cost_usd: true`` is a corrupt field, not one dollar, and
    ``turns: true`` is not one turn.

    **Turns are not counted, because the ledger cannot count them.** Engine
    translation (``infrastructure/engines/loop_events.py``) maps more than one
    engine event to ``TurnCompleted``, so the number of ``TurnCompleted`` events is
    an engine-dependent multiple of the number of turns. It is reported under the
    name of what it is -- ``turn_completed_events`` -- with ``turn_caveat`` beside
    it, and never as ``turns``.

    **Distributions** fold many timelines into one ``PhaseDistribution`` per
    phase: one sample per measured ``(project, cycle, phase)`` total, nearest-rank
    order statistics, and a count of the totals that could not be measured. A phase
    with no measured total has an empty distribution (count 0, every statistic
    None), never a zero.
    """

    TURN_EVENT_CAVEAT: Final = (
        "turn_completed_events counts TurnCompleted ledger events, not turns. "
        "Engine translation (infrastructure/engines/loop_events.py) maps both "
        "chatter.assistant and turn.completed to TurnCompleted for claudeloop, "
        "codexloop's turn.failed as well as turn.completed, and every "
        "qwenloop text_delta, so the count overstates real turns by an "
        "engine-dependent factor. Do not present it, or a rate derived from it, "
        "as a number of turns."
    )

    """The default ``turn_caveat``. A constructor argument rather than a fixed
string, so the text can follow the translation table when that is fixed
without anyone editing this module (ADR-0018)."""

    _NO_DURATION: Final = timedelta(0)

    @classmethod
    @functools.cache
    def no_spend(cls) -> PhaseSpend:
        return PhaseSpend()

    """The additive identity, and the spend of a visit nothing was charged to."""

    @classmethod
    @functools.cache
    def ledger_spend_rule(cls) -> LedgerSpendRule:
        return LedgerSpendRule()

    """The published default rule; annotated so ``mypy --strict`` checks it
against its seam, for the reason ``PHASE_TIMING`` below gives."""

    @classmethod
    @functools.cache
    def phase_timing(cls) -> PhaseTimingProjection:
        from vibey.domain.engine.services.phase_timing_projection import PhaseTimingProjection

        return PhaseTimingProjection()

    """The published default projection. The annotation is load-bearing: a
``runtime_checkable`` Protocol only checks member names at runtime, so this
assignment is what makes ``mypy --strict`` verify that the projection -- and,
through its return types, every value object above -- satisfies the declared
seam."""

    _PHASE_INDEX: Final = {phase: index for index, phase in enumerate(Phase)}

    @classmethod
    @functools.cache
    def phase_distributions(cls) -> PhaseDistributionProjection:
        from vibey.domain.engine.services.phase_distribution_projection import (
            PhaseDistributionProjection,
        )

        return PhaseDistributionProjection()

    """The published default. The annotation is load-bearing, as `PHASE_TIMING`'s is: it is what
makes `mypy --strict` verify the projection against its declared seam."""
