# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.services.interfaces.features_config_interface import (
    FeaturesConfigInterface,
)


@dataclass(frozen=True, slots=True)
class FeaturesConfig(FeaturesConfigInterface):
    # Off unless declared: the sovereign local runner on GPT-OSS (ADR-0064).
    gptossloop: bool = False
    # The same runner on a Qwen model; opt-in.
    qwenloop: bool = False
    claudeloop_local: bool = False

    def enables(self, engine: str) -> bool:
        """Whether the switch for a local engine id is on; paid engines need none."""
        from vibey.domain.engine.services.config import Config

        key = Config.LOCAL_ENGINE_FEATURES.get(engine)
        return key is None or bool(getattr(self, key))
