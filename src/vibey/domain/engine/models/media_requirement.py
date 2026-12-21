# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.media_modality import MediaModality


@dataclass(frozen=True, slots=True)
class MediaRequirement:
    modality: MediaModality
    allow_external: bool = False
    max_cost_per_unit: float | None = None
    output_format: str | None = None
    reference_inputs: int = 0
