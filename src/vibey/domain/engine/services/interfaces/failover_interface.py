# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Failover` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.capacity_signal_classifier_interface import (
        CapacitySignalClassifierInterface,
    )
    from vibey.domain.engine.services.interfaces.failover_policy_interface import (
        FailoverPolicyInterface,
    )
    from vibey.domain.engine.services.interfaces.probe_verdict_reader_interface import (
        ProbeVerdictReaderInterface,
    )


@runtime_checkable
class FailoverInterface(Protocol):
    @classmethod
    def failover_policy(cls) -> FailoverPolicyInterface: ...

    @classmethod
    def probe_verdicts(cls) -> ProbeVerdictReaderInterface: ...

    @classmethod
    def capacity_signals(cls) -> CapacitySignalClassifierInterface: ...
