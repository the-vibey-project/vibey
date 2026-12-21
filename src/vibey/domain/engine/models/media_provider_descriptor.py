# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.media_modality import MediaModality


@dataclass(frozen=True, slots=True)
class MediaProviderDescriptor:
    provider_id: str
    modalities: frozenset[MediaModality]
    reference_input_limit: int
    output_formats: frozenset[str]
    region: str
    retention_policy: str
    safety_policy: str
    cost_per_unit: float
    long_running: bool
    external: bool  # False: local/self-hosted, tried first. True: hosted fallback.
    declared_paid: bool = False
    """A human wrote a paid declaration for this provider (sub-doctrine 8.b). A provider
    with a cost and no declaration is never eligible, whatever else is true of it."""
