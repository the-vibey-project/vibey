# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.qwenloop.models.model_profile import ModelProfile
from vibey.domain.qwenloop.models.ollama_artifact import OllamaArtifact


@dataclass(frozen=True, slots=True)
class ModelEntry:
    name: str
    family: str
    total_params_b: float
    active_params_b: float
    license_spdx: str
    license_osi: bool
    min_ram_gib: int
    context_window: int
    ollama: OllamaArtifact | None
    gguf: ModelProfile | None
    evidence: str
    recorded: str
    unverified: tuple[str, ...] = ()
