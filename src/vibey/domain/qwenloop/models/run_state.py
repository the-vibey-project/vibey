# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.qwenloop.contracts.chat_message import ChatMessage
from vibey.domain.qwenloop.models.run_status import RunStatus


@dataclass(slots=True)
class RunState:
    run_id: str
    status: RunStatus = RunStatus.CREATED
    turns: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    transcript: list[ChatMessage] = field(default_factory=list)
