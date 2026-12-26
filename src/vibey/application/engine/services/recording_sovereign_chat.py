# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.application.engine.contracts.pinned_chat_request import PinnedChatRequest
from vibey.application.engine.contracts.routed_chat_answer import RoutedChatAnswer
from vibey.application.engine.services.interfaces.recording_sovereign_chat_interface import (
    RecordingSovereignChatInterface,
)
from vibey.application.engine.services.interfaces.routed_chat_recorder_interface import (
    RoutedChatRecorderInterface,
)
from vibey.application.engine.services.interfaces.sovereign_chat_port_interface import (
    SovereignChatPortInterface,
)


class RecordingSovereignChat(RecordingSovereignChatInterface):
    """Asks through a port and records the answer (sub-doctrine 7.c).

    A recorder that fails raises, so an answer is never used unrecorded."""

    def __init__(
        self, port: SovereignChatPortInterface, recorder: RoutedChatRecorderInterface
    ) -> None:
        self._port = port
        self._recorder = recorder

    async def ask(self, request: PinnedChatRequest) -> RoutedChatAnswer:
        answer = await self._port.ask(request)
        await self._recorder.record(request, answer)
        return answer
