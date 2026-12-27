# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""How a process invokes its loop engines, and where the loop bus is."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.domain.engine.services.config import Config
from vibey.domain.engine.services.loop_services_config import LoopServicesConfig


@dataclass(frozen=True, slots=True)
class EngineInvocationSettings:
    """`subprocess` runs a loop engine as a local process; `service` sends it over the bus
    (ADR-0044 §14). This is independent of the job queue's backend."""

    mode: str = "subprocess"
    amqp_url: str | None = field(default=None, repr=False)  # it can carry a password
    vhost: str = "/"
    prefix: str = "vibey"
    loop_services: LoopServicesConfig = field(default_factory=LoopServicesConfig)

    @classmethod
    def from_sources(
        cls, config: VibeyConfig | None, environ: Mapping[str, str]
    ) -> "EngineInvocationSettings":
        """The environment first (an empty value counts as unset), then `[engines]`,
        `[bus]` and `[loop_services]`, then the defaults."""
        base = cls()
        if config is not None:
            base = cls(
                mode=config.engines.invocation,
                amqp_url=config.bus.amqp_url,
                vhost=config.bus.vhost,
                prefix=config.bus.prefix,
                loop_services=config.loop_services,
            )
        mode = environ.get("VIBEY_ENGINE_INVOCATION") or base.mode
        if mode not in Config.ENGINE_INVOCATIONS:
            raise ConfigError(
                "VIBEY_ENGINE_INVOCATION",
                f"must be one of {Config.ENGINE_INVOCATIONS}, got {mode!r}",
            )
        return cls(
            mode=mode,
            amqp_url=environ.get("VIBEY_BUS_AMQP_URL") or base.amqp_url,
            vhost=environ.get("VIBEY_BUS_VHOST") or base.vhost,
            prefix=environ.get("VIBEY_BUS_PREFIX") or base.prefix,
            loop_services=base.loop_services,
        )
