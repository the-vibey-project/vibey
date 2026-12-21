# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from vibey.infrastructure.bootstrap.services.openai import Openai


class AiUsageTracker:
    """Class facade around the module-level singleton.

    Mostly here for callers that prefer to inject a tracker instance; the
    module-level functions are the canonical entry points.
    """

    record_usage = staticmethod(Openai.record_usage)
    acquire = staticmethod(Openai.acquire)
    record_rate_limit_event = staticmethod(Openai.record_rate_limit_event)
    usage_snapshot = staticmethod(Openai.usage_snapshot)
    check_thresholds_and_alert = staticmethod(Openai.check_thresholds_and_alert)
    reset_state = staticmethod(Openai.reset_state)
