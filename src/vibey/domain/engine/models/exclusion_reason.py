# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The loops' ledger and measurement vocabulary (ADR-0046 sections 2, 3 and 10, 8.g).

Four pure values: why one adapter of the pool could not take a job (`AdapterExclusion`), what a
paid selection declares (`PaidFallbackDeclaration`, sub-doctrine 8.a), what a route decision
writes to the ledger (`LoopRoutedRecord`), and one measured fact about a loop
(`LoopMeasurement`, 8.g). Every payload is JSON-safe and carries no clock-derived deadline:
non-negotiable 2 keeps a capacity time out of any record that crosses a process boundary or
lands in a durable one. The module is pure -- every `at` and `latency_ms` is supplied by the
caller; nothing here reads a clock.
"""

from enum import StrEnum


class ExclusionReason(StrEnum):
    """Why an adapter could not take a job: the eight reasons ADR-0046 section 2 lists, then
    `NO_WEIGHT` -- eligible, but its effective weight rounded to 0 (ADR-0005's SWRR), so that
    "eligible but never selected" is told apart from every excluding rule."""

    NO_HEALTH_ROW = "no_health_row"
    NOT_INSTALLED = "not_installed"
    CONFORMANCE_FAILED = "conformance_failed"
    AUTHENTICATION_STALE = "authentication_stale"
    CIRCUIT_OPEN = "circuit_open"
    EXCLUDED_BY_JOB = "excluded_by_job"
    MISSING_CAPABILITY = "missing_capability"
    UNROUTABLE = "unroutable"
    NO_WEIGHT = "no_weight"
