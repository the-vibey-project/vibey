# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from typing import Protocol

from vibey.bootstrap.engine.services.interfaces.resources_factory_interface import (
    ResourcesFactoryInterface,
)


class PostgresResourcesFactoryInterface(ResourcesFactoryInterface, Protocol):
    """The production factory's seam: `ResourcesFactoryInterface` over PostgreSQL."""
