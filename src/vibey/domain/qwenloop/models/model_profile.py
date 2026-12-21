# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.qwenloop.models.backend import Backend


@dataclass(frozen=True, slots=True)
class ModelProfile:
    name: str
    backend: Backend
    repository: str
    revision: str
    filename: str | None
    sha256: str | None
    size: int | None
    quantization: str
    context_window: int = 32_768
