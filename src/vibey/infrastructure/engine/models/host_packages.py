# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class HostPackages:
    """Host package installation for the declared local stack."""

    HOMEBREW_REQUIRED: Final = "Homebrew is required on macOS and is not on PATH: install it with the signed .pkg from https://github.com/Homebrew/brew/releases/latest (vibey never pipes a remote script into a shell), then re-run `vibey install`"
