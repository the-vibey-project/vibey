# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Seams the notification adapters declare. Interfaces declare; they never consume."""

from vibey.infrastructure.engine.notify.interfaces.service_interface import (
    NotificationServiceInterface,
)

__all__ = ["NotificationServiceInterface"]
