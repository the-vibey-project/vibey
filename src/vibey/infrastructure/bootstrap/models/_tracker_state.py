# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field

from vibey.infrastructure.bootstrap.models._deployment_cumulative import _DeploymentCumulative
from vibey.infrastructure.bootstrap.models._usage_entry import _UsageEntry
from vibey.infrastructure.bootstrap.services.openai import Openai


@dataclass
class _TrackerState:
    recent: deque[_UsageEntry] = field(
        default_factory=lambda: deque(maxlen=Openai._RECENT_USAGE_MAXLEN)
    )
    cumulative: dict[str, _DeploymentCumulative] = field(default_factory=dict)
    last_alert_fired: dict[str, float] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)
