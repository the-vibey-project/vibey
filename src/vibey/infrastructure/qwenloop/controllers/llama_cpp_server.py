# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.qwenloop.models.backend import Backend
from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.infrastructure.qwenloop.controllers.interfaces.llama_cpp_server_interface import (
    LlamaCppServerInterface,
)
from vibey.infrastructure.qwenloop.controllers.open_ai_server import OpenAIServer


class LlamaCppServer(OpenAIServer, LlamaCppServerInterface):
    binary = "llama-server"
    backend = Backend.LLAMA_CPP

    def _argv(self, profile: ModelProfile, port: int, token: str) -> tuple[str, ...]:
        model = self.cache_dir / "models" / profile.name / str(profile.filename)
        if not model.is_file():
            raise FileNotFoundError(f"model is not installed: {model}")
        return (
            self.binary,
            "--model",
            str(model),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--ctx-size",
            str(profile.context_window),
            "--api-key",
            token,
            "--jinja",
        )
