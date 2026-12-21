# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class ServiceManager(StrEnum):
    SYSTEMD = "systemd"
    BREW_SERVICES = "brew-services"
    MACOS_APP = "macos-app"
