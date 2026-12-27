# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Sequence

from vibey.domain.engine.models.defect_verdict import DefectVerdict
from vibey.domain.engine.services.failure_signature import FailureSignature
from vibey.domain.engine.services.interfaces.repeated_failure_policy_interface import (
    RepeatedFailurePolicyInterface,
)


class RepeatedFailurePolicy(RepeatedFailurePolicyInterface):
    """Judges a job's recent failures, newest first. Stateless."""

    def judge(self, recent: Sequence[FailureSignature], *, threshold: int) -> DefectVerdict | None:
        """A verdict when the newest `threshold` failures share one signature; None when
        they do not, when fewer are recorded, or when `threshold` switches the check off
        (below `MIN_IDENTICAL_FAILURES`, which `[queue.defect]` spells 0)."""
        from vibey.domain.engine.services.defect import Defect

        if threshold < Defect.MIN_IDENTICAL_FAILURES or len(recent) < threshold:
            return None
        latest = recent[0]
        identical = 0
        for signature in recent:
            if signature.digest != latest.digest:
                break
            identical += 1
        if identical < threshold:
            return None
        return DefectVerdict(signature=latest, identical=identical)
