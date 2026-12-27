# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import sys
from typing import ClassVar

from vibey.infrastructure.gh.services.darwin_device_probe import DarwinDeviceProbe
from vibey.infrastructure.gh.services.darwin_host_sampler import DarwinHostSampler
from vibey.infrastructure.gh.services.interfaces.device_probe_interface import DeviceProbeInterface
from vibey.infrastructure.gh.services.interfaces.host_memory_sampler_interface import (
    HostMemorySamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.interfaces.platform_probes_interface import (
    PlatformProbesInterface,
)
from vibey.infrastructure.gh.services.interfaces.runner_parallelism_interface import (
    RunnerParallelismInterface,
)
from vibey.infrastructure.gh.services.linux_device_probe import LinuxDeviceProbe
from vibey.infrastructure.gh.services.linux_host_sampler import LinuxHostSampler
from vibey.infrastructure.gh.services.mac_os_app_parallelism import MacOSAppParallelism
from vibey.infrastructure.gh.services.systemd_parallelism import SystemdParallelism


class PlatformProbes(PlatformProbesInterface):
    """The probes, and the runner controls, that fit the machine this actually is.

    Every platform assumption lives in the classes these return; nothing else in this
    module names an operating system.
    """

    #: Where the macOS app keeps its runner, and where Ollama's Linux installer puts it.
    BINARIES: ClassVar[dict[str, str]] = {
        "darwin": "/Applications/Ollama.app/Contents/Resources/ollama",
        "linux": "/usr/local/bin/ollama",
    }

    @staticmethod
    def _linux(platform_name: str) -> bool:
        return (platform_name or sys.platform).startswith("linux")

    @classmethod
    def host_sampler(cls, platform_name: str = "") -> HostMemorySamplerInterface:
        if cls._linux(platform_name):
            return LinuxHostSampler()
        return DarwinHostSampler()

    @classmethod
    def device_probe(cls, platform_name: str = "") -> DeviceProbeInterface:
        if cls._linux(platform_name):
            return LinuxDeviceProbe()
        return DarwinDeviceProbe()

    @classmethod
    def parallelism(
        cls, client: OllamaClientInterface, platform_name: str = ""
    ) -> RunnerParallelismInterface:
        if cls._linux(platform_name):
            return SystemdParallelism(client)
        return MacOSAppParallelism(client)

    @classmethod
    def default_binary(cls, platform_name: str = "") -> str:
        return cls.BINARIES["linux" if cls._linux(platform_name) else "darwin"]
