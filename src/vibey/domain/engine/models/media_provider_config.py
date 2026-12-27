# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MediaProviderConfig:
    """One `[media.providers.<id>]` table: a provider that speaks the vibey media
    protocol over HTTP. `token_env` names an environment variable; a secret is never
    written into the file (and never read from it)."""

    provider_id: str
    url: str
    weight: int = 1
    modalities: tuple[str, ...] = ("image",)
    output_formats: tuple[str, ...] = ("png",)
    external: bool = False
    declared_paid: bool = False
    cost_per_unit: float = 0.0
    region: str = "local"
    retention_policy: str = "unspecified"
    safety_policy: str = "default"
    long_running: bool = True
    reference_input_limit: int = 0
    token_env: str | None = None
