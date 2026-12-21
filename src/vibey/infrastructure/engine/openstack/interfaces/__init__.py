# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Seams the OpenStack adapter declares. Interfaces declare; they never consume."""

from vibey.infrastructure.engine.openstack.interfaces.heat_interface import (
    HeatTemplateRendererInterface,
)

__all__ = ["HeatTemplateRendererInterface"]
