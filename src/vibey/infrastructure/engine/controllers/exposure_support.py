# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from typing import Final

from vibey.infrastructure.engine.controllers.hub_exposure_check import HubExposureCheck
from vibey.infrastructure.engine.controllers.interfaces.exposure_support_interface import (
    ExposureSupportInterface,
)


class ExposureSupport(ExposureSupportInterface):
    """Is a running hub's network exposure declared? `vibey doctor`'s `hub-exposure` line.

    `vibey serve` refuses to bind a LAN address the configuration does not declare, so an
    undeclared exposure means the declaration changed under a running hub -- `[hub] lan`
    switched off, or the file replaced -- or something bound it by other means. Either way
    the hub is listening where nothing written down says it may, and that is a FAIL
    (sub-doctrines 10.f and 10.j): a surface nobody declared is not configuration, it is an
    accident.

    The verdict names what the evidence is: `PASS` for loopback or a declared LAN address,
    `FAIL` for an undeclared one, and `UNKNOWN` when no hub is running (nothing to judge) or
    the runtime record names a process that is gone (stale: it proves nothing).
    """

    CHECK_NAME: Final = "hub-exposure"

    @classmethod
    @functools.cache
    def hub_exposure(cls) -> HubExposureCheck:
        return HubExposureCheck()

    """The check `vibey doctor` and the hub's own doctor both run."""
