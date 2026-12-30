# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.domain.engine.services.interfaces.defect_answer_policy_interface import (
    DefectAnswerPolicyInterface,
)
from vibey.domain.engine.services.job import Job


class DefectAnswerPolicy(DefectAnswerPolicyInterface):
    """What an answer to a `defect` gate does to its job. Stateless."""

    def abandons(self, gate_kind: str, answer: Mapping[str, object] | None) -> bool:
        """True only for a defect or unstartable-gate answer of `{"choice": "abandon"}`: that job is
        cancelled when the answer lands. Every other answer -- `requeue`, or anything a
        person typed -- runs it once more, the way "answer anything to retry" always has."""
        from vibey.domain.engine.services.defect import Defect

        return (
            gate_kind
            in (
                Job.DEFECT_GATE_KIND,
                Job.UNSTARTABLE_GATE_KIND,
                Job.UNREADABLE_REPLY_GATE_KIND,
            )
            and answer is not None
            and answer.get("choice") == Defect.DEFECT_ABANDON
        )
