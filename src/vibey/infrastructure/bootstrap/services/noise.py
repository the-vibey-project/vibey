# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging

from vibey.infrastructure.bootstrap.services.interfaces.noise_interface import NoiseInterface


class Noise(NoiseInterface):
    """Silence chatty third-party loggers.

    The defaults are aggressively chosen for Azure-heavy applications. Apps can
    add more via ``register_noisy_logger(name)``.
    """

    _DEFAULT_NOISY_LOGGERS: list[str] = [
        "pdfminer",
        "pdfplumber",
        "azure.core.pipeline.policies.http_logging_policy",
        "azure.identity",
        "azure.servicebus",
        "azure.storage",
        "urllib3",
        "urllib3.connectionpool",
        "httpx",
        "httpcore",
        "asyncio",
        "msal",
        "apscheduler.scheduler",
    ]

    @staticmethod
    def register_noisy_logger(name: str) -> None:
        """Append a logger name to the default registry for the lifetime of the process."""
        if name and name not in Noise._DEFAULT_NOISY_LOGGERS:
            Noise._DEFAULT_NOISY_LOGGERS.append(name)

    @staticmethod
    def silence_noisy_loggers(
        *names: str,
        level: int = logging.WARNING,
        include_defaults: bool = True,
    ) -> None:
        """Clamp the named loggers to ``level``.

        Only the named loggers are affected — root is never touched, so callers
        can leave root at DEBUG while these stay quiet.
        """
        targets: list[str] = []
        if include_defaults:
            targets.extend(Noise._DEFAULT_NOISY_LOGGERS)
        targets.extend(names)
        seen: set[str] = set()
        for name in targets:
            if not name or name in seen:
                continue
            seen.add(name)
            logging.getLogger(name).setLevel(level)
