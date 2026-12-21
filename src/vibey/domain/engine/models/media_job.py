# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.media_job_state import MediaJobState


@dataclass(frozen=True, slots=True)
class MediaJob:
    provider_id: str
    operation_id: str
    state: MediaJobState
    detail: str = ""
    asset_id: str = ""
    output_format: str = ""
