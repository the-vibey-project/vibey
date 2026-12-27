# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os

from vibey.domain.engine.models.exposure import Exposure
from vibey.domain.engine.services.hub_binding import HubBinding
from vibey.domain.engine.services.interfaces.hub_binding_policy_interface import (
    HubBindingPolicyInterface,
)
from vibey.infrastructure.engine.controllers.interfaces.hub_exposure_check_interface import (
    HubExposureCheckInterface,
)
from vibey.infrastructure.engine.models.exposure_finding import ExposureFinding
from vibey.infrastructure.engine.models.hub_settings import HubSettings
from vibey.infrastructure.engine.services.interfaces.local_token_store_interface import (
    LocalTokenStoreInterface,
)


class HubExposureCheck(HubExposureCheckInterface):
    """Judges a running hub's bound address against `[hub] lan`.

    Declared by `interfaces/exposure_interface.py::HubExposureCheckInterface`."""

    def __init__(self, binding: HubBindingPolicyInterface = HubBinding.hub_binding()) -> None:
        self._binding = binding

    def run(self, settings: HubSettings, store: LocalTokenStoreInterface) -> ExposureFinding:
        try:
            record = store.serving()
        except ValueError as exc:
            return ExposureFinding("UNKNOWN", f"the runtime record cannot be read: {exc}")
        if record is None:
            return ExposureFinding("UNKNOWN", "no hub is running; nothing is exposed")
        if not self._alive(record.pid):
            return ExposureFinding(
                "UNKNOWN", f"the runtime record names process {record.pid}, which is gone"
            )
        where = f"{record.host}:{record.port}"
        exposure = self._binding.exposure(record.host, lan_declared=settings.lan)
        if exposure is Exposure.LOOPBACK:
            return ExposureFinding("PASS", f"the hub listens on loopback only ({where})")
        if exposure is Exposure.DECLARED_LAN:
            return ExposureFinding("PASS", f"the hub listens on {where}, declared by [hub] lan")
        return ExposureFinding(
            "FAIL",
            f"the hub listens on {where}, and vibey.toml does not declare [hub] lan = true",
        )

    @staticmethod
    def _alive(pid: int) -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            # The process exists and belongs to another account.
            return True
        return True
