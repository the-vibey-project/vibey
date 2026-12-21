# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Which media provider takes the next asset of a modality (plan section 14.3).

Eligibility first (modality, format, references, region/consent, declared-paid, cost
ceiling, liveness), then the modality's own smooth-weighted-round-robin cursor over the
eligible set only. The cursor is persisted per ``(project, cycle, modality)`` and
advances only when a provider is actually chosen, so a modality with nothing eligible
leaves it where it was and no provider is starved inside its eligible set.
"""

from enum import StrEnum


class NoProvider(StrEnum):
    NONE_DECLARED = "none_declared"
    """No provider could ever serve the asset as declared: a person has to declare one."""
    UNAVAILABLE = "unavailable"
    """A provider is declared but none is reachable now: waiting may fix it."""
