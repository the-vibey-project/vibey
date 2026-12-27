# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import TYPE_CHECKING
from uuid import NAMESPACE_URL, uuid5

from vibey.domain.engine.services.interfaces.correlation_interface import CorrelationInterface

if TYPE_CHECKING:
    from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation


class Correlation(CorrelationInterface):
    """The delivery correlation id: one identifier for one delivery, end to end.

    A delivery is everything a project's run does across the six phases and every
    repository it touches. ``event.correlation_id`` was minted with ``uuid4()`` at
    roughly ten separate sites, so one delivery left behind ten unrelated ids and
    reconstructing it from the ledger meant joining by hand (issue #89). This module
    derives the one id all of them now write.

    **The id is keyed on the project alone, never on (project, cycle).** ``cycle``
    increments on every REVIEW loop-back (``application/review_triage_handler.py``),
    so keying on it would mint a fresh id each time the delivery went round again --
    several ids for the one delivery, which is the opposite of the point. ``cycle``
    stays what it already is: a field beside the id, not part of it.

    Derivation is ``uuid5`` rather than ``uuid4``: the same project yields the same
    correlation id in every worker, in every process, after every restart, with
    nothing to store and nothing to hand across a process boundary. That also keeps
    this module inside ``domain/``'s purity rule -- no clock, no randomness, no I/O.

    What used to be carried by ``correlation_id`` -- "these events came from one
    engine run" -- moves to ``LedgerEvent.causation_id``, which already existed and
    was always ``None``. ``correlation_id`` is now the outer scope (the delivery)
    and ``causation_id`` the inner (the run that caused the event).
    """

    DELIVERY_NAMESPACE_URI = "https://the-vibey-project.github.io/vibey/delivery"

    DELIVERY_NAMESPACE = uuid5(NAMESPACE_URL, DELIVERY_NAMESPACE_URI)

    @classmethod
    @functools.cache
    def delivery_correlation(cls) -> DeliveryCorrelation:
        from vibey.domain.engine.services.delivery_correlation import DeliveryCorrelation

        return DeliveryCorrelation()
