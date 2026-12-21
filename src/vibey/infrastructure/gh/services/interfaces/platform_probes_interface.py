# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What `PlatformProbes` offers: the signatures of its public methods; interfaces declare, they never consume."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.services.interfaces.device_probe_interface import (
        DeviceProbeInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.host_memory_sampler_interface import (
        HostMemorySamplerInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
        OllamaClientInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.runner_parallelism_interface import (
        RunnerParallelismInterface,
    )


@runtime_checkable
class PlatformProbesInterface(Protocol):
    @classmethod
    def host_sampler(cls, platform_name: str = ...) -> HostMemorySamplerInterface: ...

    @classmethod
    def device_probe(cls, platform_name: str = ...) -> DeviceProbeInterface: ...

    @classmethod
    def parallelism(
        cls, client: OllamaClientInterface, platform_name: str = ...
    ) -> RunnerParallelismInterface: ...

    @classmethod
    def default_binary(cls, platform_name: str = ...) -> str: ...
