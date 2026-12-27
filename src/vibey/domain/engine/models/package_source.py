# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from enum import StrEnum


class PackageSource(StrEnum):
    PACMAN = "pacman"
    AUR = "aur"
    DNF = "dnf"
    BREW_FORMULA = "brew-formula"
    BREW_CASK = "brew-cask"
    NONE = "none"
