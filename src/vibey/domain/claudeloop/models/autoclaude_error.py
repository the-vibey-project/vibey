# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Domain-level error hierarchy. Pure — carries no I/O state."""

from __future__ import annotations


class AutoclaudeError(Exception):
    """Base class for every error raised by claudeloop's own logic."""
