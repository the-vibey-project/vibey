# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class EngineConfig:
    """What a `vm` job needs, read once from the project's `isolation` record."""

    INSTANCE_PREFIX = "vibey-vm-"

    """Every instance this package creates starts with this: the only label Lima gives an instance
that outlives the process, so it is how `limactl list` finds what a killed worker left."""
