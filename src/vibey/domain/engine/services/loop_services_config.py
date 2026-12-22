# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.engine.models.loop import Loop
from vibey.domain.engine.services.interfaces.loop_services_config_interface import (
    LoopServicesConfigInterface,
)
from vibey.domain.engine.services.loop_config import LoopConfig
from vibey.domain.engine.services.sovereign_model import SovereignModel


@dataclass(frozen=True, slots=True)
class LoopServicesConfig(LoopServicesConfigInterface):
    root: str = "/"
    state_dir: str = ""
    sovereignloop: LoopConfig = field(
        default_factory=lambda: LoopConfig(default_model=SovereignModel.default_sovereign_tag())
    )
    paidloop: LoopConfig = field(default_factory=LoopConfig)

    def for_loop(self, loop: Loop) -> LoopConfig:
        return self.sovereignloop if loop is Loop.SOVEREIGNLOOP else self.paidloop
