# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from uuid import UUID

from vibey.domain.engine.models.run_control_command import RunControlCommand
from vibey.domain.engine.models.run_supersede import RunSupersede


@dataclass(frozen=True, slots=True)
class RunControl:
    run_id: UUID | None
    command: RunControlCommand
    text: str | None
    supersedes: RunSupersede | None

    def __post_init__(self) -> None:
        if self.command is RunControlCommand.SUPERSEDE:
            if self.supersedes is None or self.run_id is not None:
                raise ValueError(
                    "RunControl.supersedes is required and RunControl.run_id must be None "
                    "for supersede"
                )
            return
        if self.run_id is None or self.supersedes is not None:
            raise ValueError(
                "RunControl.run_id is required and RunControl.supersedes must be None "
                f"for {self.command}"
            )
        prompts = (RunControlCommand.PROMPT_NOW, RunControlCommand.PROMPT_AT_BREAK)
        if self.command in prompts and not self.text:
            raise ValueError(f"RunControl.text must not be empty for {self.command}")
