# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.gh.services.device_fingerprint import DeviceFingerprint
from vibey.infrastructure.gh.services.interfaces.device_fingerprinter_interface import (
    DeviceFingerprinterInterface,
)
from vibey.infrastructure.gh.services.interfaces.device_probe_interface import DeviceProbeInterface
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.platform_probes import PlatformProbes


class DeviceFingerprinter(DeviceFingerprinterInterface):
    """This device, this runner and this model, as a `DeviceFingerprint`.

    The machine is read by a platform's `DeviceProbeInterface` (`PlatformProbes` picks it);
    the runner's version and the model's digest are read from the runner itself. A field
    that cannot be read stays empty, and `DeviceFingerprint.missing` names it: an unreadable
    device is never keyed to a guess.
    """

    def __init__(
        self, client: OllamaClientInterface, *, probe: DeviceProbeInterface | None = None
    ) -> None:
        self._client = client
        self._probe = probe or PlatformProbes.device_probe()

    def fingerprint(self, model: str, context_window: int) -> DeviceFingerprint:
        version = self._client.version()
        return DeviceFingerprint(
            **self._probe.machine(),
            runtime=f"ollama {version}" if version else "",
            model=model,
            model_digest=self._client.digest(model),
            context_window=context_window,
        )
