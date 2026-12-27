# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.application.engine.models.design_stage import DesignStage
from vibey.application.engine.services.design import Design
from vibey.application.engine.services.interfaces.interview_session_interface import (
    InterviewSessionInterface,
)


@dataclass(frozen=True, slots=True)
class InterviewSession(InterviewSessionInterface):
    stage_index: int

    @classmethod
    def start(cls) -> "InterviewSession":
        return cls(stage_index=0)

    @property
    def complete(self) -> bool:
        return self.stage_index == len(Design.DESIGN_STAGES)

    @property
    def stage(self) -> DesignStage:
        if self.complete:
            raise ValueError("the interview is complete")
        return Design.DESIGN_STAGES[self.stage_index]

    def advance(self) -> "InterviewSession":
        if self.complete:
            raise ValueError("the interview is complete")
        return InterviewSession(stage_index=self.stage_index + 1)
