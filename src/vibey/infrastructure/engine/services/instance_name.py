# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import re

from vibey.infrastructure.engine.services.interfaces.instance_name_interface import (
    InstanceNameInterface,
)


class InstanceName(InstanceNameInterface):
    """A harness instance name, made from any text such as a host name."""

    @staticmethod
    def sanitize(raw: str) -> str:
        name = re.sub(r"[^a-z0-9-]", "-", raw.lower()).strip("-")
        return name[:63].rstrip("-") or "localhost"
