# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class BackendStatus:
    """What `doctor` learned by asking a profile's ``base_url`` directly.

    ``models`` is None when the server answered but offers no model listing the
    probe understands — reachable, but the tiers could not be verified.
    """

    reachable: bool
    detail: str
    models: tuple[str, ...] | None = None
