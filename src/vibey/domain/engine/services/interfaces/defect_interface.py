# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `Defect` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.domain.engine.services.interfaces.defect_answer_policy_interface import (
        DefectAnswerPolicyInterface,
    )
    from vibey.domain.engine.services.interfaces.failure_normalizer_interface import (
        FailureNormalizerInterface,
    )
    from vibey.domain.engine.services.interfaces.repeated_failure_policy_interface import (
        RepeatedFailurePolicyInterface,
    )


@runtime_checkable
class DefectInterface(Protocol):
    @classmethod
    def failure_normalizer(cls) -> FailureNormalizerInterface: ...

    @classmethod
    def repeated_failure_policy(cls) -> RepeatedFailurePolicyInterface: ...

    @classmethod
    def defect_answers(cls) -> DefectAnswerPolicyInterface: ...
