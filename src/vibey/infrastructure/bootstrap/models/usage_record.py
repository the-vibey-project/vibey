# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class UsageRecord:
    service: str
    units: float
    unit_type: str
    timestamp: float = field(default_factory=time.time)
