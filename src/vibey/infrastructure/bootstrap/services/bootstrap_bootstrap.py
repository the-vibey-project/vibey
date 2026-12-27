# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable, MutableMapping
from pathlib import Path

from vibey.infrastructure.bootstrap.services.bootstrap_logging import BootstrapLogging
from vibey.infrastructure.bootstrap.services.interfaces.bootstrap_bootstrap_interface import (
    BootstrapBootstrapInterface,
)


class BootstrapBootstrap(BootstrapBootstrapInterface):
    """v1-compatible wrappers and helpers.

    ``ensure_bootstrap()`` is the lazy idempotent entry-point most apps want;
    ``load_local_settings()`` mirrors the Azure Functions ``local.settings.json``
    convention for ergonomic dev setups.
    """

    _bootstrap_initialized: bool = False

    @staticmethod
    def _mock_bootstrap_enabled() -> bool:
        raw = os.environ.get("USE_MOCK_BOOTSTRAP", "")
        return raw.strip().lower() in {"1", "true", "yes", "on"}

    @staticmethod
    def bootstrap_initialized() -> bool:
        """Process-local state probe — useful for /api/health/ready endpoints."""
        return BootstrapBootstrap._bootstrap_initialized

    @staticmethod
    def ensure_bootstrap(initialize: Callable[[], object] | None = None) -> None:
        """Lazy idempotent wrapper around v1 ``initialize_application``.

        Short-circuits when ``USE_MOCK_BOOTSTRAP`` is truthy (sets the
        initialized flag and returns without contacting Azure). On real
        bootstrap, calls v1 ``initialize_application()`` and sets the flag.
        Re-raises on failure after logging at ERROR with traceback.
        """
        pass
        if BootstrapBootstrap._bootstrap_initialized:
            return
        logger = BootstrapLogging.get_bootstrap_logger(__name__)
        if BootstrapBootstrap._mock_bootstrap_enabled():
            logger.info("Bootstrap mock mode active; skipping Azure connections")
            BootstrapBootstrap._bootstrap_initialized = True
            return
        try:
            if initialize is None:
                from vibey.infrastructure.bootstrap.services.application_bootstrap import (
                    ApplicationBootstrap,
                )

                initialize = ApplicationBootstrap.initialize_application
            initialize()
            BootstrapBootstrap._bootstrap_initialized = True
        except Exception:
            logger.error("Bootstrap initialization failed", exc_info=True)
            raise

    @staticmethod
    def load_local_settings(
        path: str | Path = "local.settings.json",
        environ: MutableMapping[str, str] | None = None,
    ) -> int:
        """Load env vars from an Azure-Functions-style ``local.settings.json``.

        Behavior:
        - Missing file: silent, returns 0.
        - Keys starting with ``_`` are documentation sentinels; skipped.
        - Never overrides an existing ``os.environ`` entry.
        - JSON / OS errors are logged at WARNING and return 0.
        """
        p = Path(path)
        if not p.exists():
            return 0
        logger = logging.getLogger(__name__)
        try:
            raw = p.read_text(encoding="utf-8")
            data = json.loads(raw)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to load local settings from %s: %s", path, exc)
            return 0
        values = data.get("Values") if isinstance(data, dict) else None
        if not isinstance(values, dict):
            return 0
        target = os.environ if environ is None else environ
        loaded = 0
        for key, value in values.items():
            if not isinstance(key, str) or key.startswith("_"):
                continue
            if key in target:
                continue
            try:
                target[key] = str(value)
                loaded += 1
            except Exception:
                continue
        return loaded

    @staticmethod
    def _reset_bootstrap_state() -> None:
        """Test-only. Refuses unless AZURE_BOOTSTRAP_ALLOW_RESET=1."""
        if os.environ.get("AZURE_BOOTSTRAP_ALLOW_RESET") != "1":
            raise RuntimeError(
                "_reset_bootstrap_state is test-only — set AZURE_BOOTSTRAP_ALLOW_RESET=1"
            )
        pass
        BootstrapBootstrap._bootstrap_initialized = False
