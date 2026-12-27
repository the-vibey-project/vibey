# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.infrastructure.qwenloop.controllers.interfaces.vllm_server_interface import (
    VllmServerInterface,
)
from vibey.infrastructure.qwenloop.controllers.open_ai_server import OpenAIServer


class VllmServer(OpenAIServer, VllmServerInterface):
    binary = "vllm"
    backend = Backend.VLLM

    def _argv(self, profile: ModelProfile, port: int, token: str) -> tuple[str, ...]:
        return (
            self.binary,
            "serve",
            profile.repository,
            "--revision",
            profile.revision,
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--api-key",
            token,
            "--enable-auto-tool-choice",
            "--tool-call-parser",
            "hermes",
            "--max-model-len",
            str(profile.context_window),
            # vLLM serves under the repository id unless told otherwise, and rejects a
            # request naming anything else; this makes the name every request sends
            # (the profile's) the name vLLM actually answers to.
            "--served-model-name",
            profile.name,
        )
