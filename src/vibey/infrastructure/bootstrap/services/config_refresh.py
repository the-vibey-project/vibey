# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import logging
import os
from collections.abc import Iterable

from vibey.infrastructure.bootstrap.services._strict_logger import _StrictLogger
from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.config_refresh_interface import (
    ConfigRefreshInterface,
)


class ConfigRefresh(ConfigRefreshInterface):
    """Dynamic log-level refresh via App Configuration.

    Wire ``refresh_log_flags`` into APScheduler at ``CronTrigger(minute='*')`` so
    ops can flip the App Config key and see it take effect within 60s without
    redeploying.
    """

    _logger = logging.getLogger(__name__)

    @staticmethod
    def _mock_enabled() -> bool:
        return os.environ.get("USE_MOCK_BOOTSTRAP", "").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

    @staticmethod
    def refresh_log_flags(
        settings: Iterable[str] = ("DEBUG_LOGGING_ENABLED", "LOG_LEVEL"),
        facade: object | None = None,
    ) -> None:
        """Re-read named settings from App Config, then reapply logging if the
        effective level changed. Best-effort end-to-end.
        """
        if ConfigRefresh._mock_enabled():
            return
        try:
            prev_level = logging.getLogger().getEffectiveLevel()

            # Step 1: read remote settings via the v2 ``refresh_setting`` hook.
            try:
                from vibey.bootstrap.bootstrap.services.package_facade import PackageFacade

                refresh = getattr(
                    PackageFacade if facade is None else facade, "refresh_setting", None
                )
                if callable(refresh):
                    refresh(*settings)
                else:
                    ConfigRefresh._logger.debug("log_flag_refresh: no refresh_setting available")
            except ImportError:
                ConfigRefresh._logger.debug("log_flag_refresh: no bootstrap importable")
            except Exception as exc:  # noqa: BLE001
                Counters.bump_counter("log_flag_refresh.remote_read_failed")
                ConfigRefresh._logger.warning(
                    "log_flag_refresh: remote read raised",
                    extra={"exception_type": type(exc).__name__, "error": str(exc)[:300]},
                )
                try:
                    from vibey.infrastructure.bootstrap.models.alert_severity import AlertSeverity
                    from vibey.infrastructure.bootstrap.services.dispatcher import Dispatcher

                    Dispatcher.alert_dev_team(
                        AlertSeverity.WARN,
                        subject="App Config refresh raised inside refresh_log_flags",
                        context={
                            "exception_type": type(exc).__name__,
                            "error": str(exc)[:300],
                        },
                        dedup_key="log_flag_refresh_remote_failed",
                    )
                except Exception:
                    pass

            # Step 2: re-apply logging if the level actually changed.
            target_level = _StrictLogger.effective_log_level()
            if target_level != prev_level:
                Counters.bump_counter("log_flag_refresh.level_changed")
                ConfigRefresh._logger.info(
                    "log_flag_refresh: re-applying logging",
                    extra={
                        "operation": "log_flag_refresh",
                        "prev_level": prev_level,
                        "new_level": target_level,
                    },
                )
                _StrictLogger.configure_logging()
            else:
                ConfigRefresh._logger.debug("log_flag_refresh: no level change")
        except Exception:
            Counters.bump_counter("log_flag_refresh.crashed")
            ConfigRefresh._logger.exception("log_flag_refresh: crashed")
