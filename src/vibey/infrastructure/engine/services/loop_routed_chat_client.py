# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The sovereign providers' chat client over the sovereign-chat port (#521).

Sub-doctrine 8.c: nothing spawns a loop directly. The providers take one
`OllamaChatClientInterface`; this is the implementation of it that asks through the port, which
decides the seat, and records every answer (7.c). It opens no socket."""

from collections.abc import Mapping

from vibey.application.engine.contracts.pinned_chat_request import PinnedChatRequest
from vibey.application.engine.services.interfaces.routed_chat_recorder_interface import (
    RoutedChatRecorderInterface,
)
from vibey.application.engine.services.interfaces.sovereign_chat_port_interface import (
    SovereignChatPortInterface,
)
from vibey.application.engine.services.recording_sovereign_chat import RecordingSovereignChat
from vibey.infrastructure.engine.services.interfaces.loop_routed_chat_client_interface import (
    LoopRoutedChatClientInterface,
)
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient


class LoopRoutedChatClient(LoopRoutedChatClientInterface):
    """Substitutes for `OllamaChatClient` at the providers' declared seam (9.b)."""

    DEFAULT_CALLER = "vibey.sovereign-provider"

    def __init__(
        self,
        *,
        port: SovereignChatPortInterface,
        recorder: RoutedChatRecorderInterface,
        model_pin: str | None = None,
        caller: str = DEFAULT_CALLER,
        base_url: str = OllamaChat.DEFAULT_OLLAMA_URL,
        context_ceiling: int = OllamaChat.DEFAULT_OLLAMA_CONTEXT,
    ) -> None:
        self._chat = RecordingSovereignChat(port, recorder)
        self._model_pin = (model_pin or "").strip() or None
        self._caller = caller
        self._base_url = base_url
        self._context_ceiling = context_ceiling

    @property
    def base_url(self) -> str:
        """Informational: the endpoint the loop's seat serves. This client never opens it."""
        return self._base_url

    @property
    def model(self) -> str:
        return self._model_pin or OllamaChat.DEFAULT_OLLAMA_MODEL

    @property
    def model_pin(self) -> str | None:
        return self._model_pin

    def context_window(self, prompt_chars: int) -> int:
        """`OllamaChatClient`'s rule, from its constants, so one prompt is never sized twice."""
        wanted = prompt_chars // OllamaChatClient.CHARS_PER_TOKEN + OllamaChatClient.CONTEXT_RESERVE
        return min(self._context_ceiling, max(OllamaChatClient.CONTEXT_FLOOR, wanted))

    async def ask(
        self, system: str, user: str, schema: Mapping[str, object] | str
    ) -> dict[str, object]:
        if isinstance(schema, str):
            # JSON mode promises a JSON object and nothing more, which is this schema.
            if schema != "json":
                raise ValueError(f"a schema must be a mapping or 'json', got {schema!r}")
            schema = {"type": "object"}
        system = f"{OllamaChat.MODEL_VOICE_CONTRACT}\n\n{system}"
        answer = await self._chat.ask(
            PinnedChatRequest(
                system=system,
                user=user,
                schema=dict(schema),
                model_pin=self._model_pin,
                num_ctx=self.context_window(len(system) + len(user)),
                caller=self._caller,
            )
        )
        return dict(answer.value)
