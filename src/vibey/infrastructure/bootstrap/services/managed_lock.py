# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Service Bus message-lock management.

``AutoLockRenewer`` defaults are conservative; this wrapper bounds its
lifetime and ensures ``.close()`` is called on every path. Swallows
construction failures — the renewer is a defense against long-running
handlers exceeding the lock duration, not a correctness gate.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Generator
from contextlib import contextmanager
from typing import Any

from vibey.infrastructure.bootstrap.services.counters import Counters
from vibey.infrastructure.bootstrap.services.interfaces.managed_lock_interface import (
    ManagedLockInterface,
)


class ManagedLock(ManagedLockInterface):
    """OO variant of :func:`lock_for_process`.

    Useful when callers need to extend the lock explicitly across multi-stage
    pipelines. Supports the context-manager protocol too.
    """

    DEFAULT_MAX_LOCK_RENEWAL_SECONDS = 3600  # 1 hour — covers the longest AI-inclusive pipeline

    _logger = logging.getLogger(__name__)

    @staticmethod
    def _new_auto_lock_renewer() -> Any:
        try:
            from azure.servicebus import AutoLockRenewer  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "sb_lock requires the servicebus dependencies: pip install 'vibey[bootstrap-all]'"
            ) from exc
        return AutoLockRenewer()

    @staticmethod
    @contextmanager
    def lock_for_process(
        receiver: Any,
        msg: Any,
        *,
        max_lock_renewal_seconds: int = DEFAULT_MAX_LOCK_RENEWAL_SECONDS,
        renewer_factory: Callable[[], Any] | None = None,
    ) -> Generator[None, None, None]:
        """Register the message with an AutoLockRenewer for the block's duration."""
        renewer: Any = None
        try:
            renewer = (renewer_factory or ManagedLock._new_auto_lock_renewer)()
            renewer.register(
                receiver,
                msg,
                max_lock_renewal_duration=max_lock_renewal_seconds,
            )
            Counters.bump_counter("sb_lock.renewer_started")
        except Exception:
            # Construction failure: the renewer is defensive — let processing
            # continue without it. The broker will redeliver if the lock expires.
            Counters.bump_counter("sb_lock.renewer_construction_failed")
            ManagedLock._logger.warning(
                "lock_for_process: AutoLockRenewer setup failed; proceeding without renewal",
                exc_info=True,
            )
            renewer = None
        try:
            yield
        finally:
            if renewer is not None:
                try:
                    renewer.close()
                except Exception:
                    Counters.bump_counter("sb_lock.close_failed")
                    ManagedLock._logger.warning(
                        "lock_for_process: renewer.close() raised", exc_info=True
                    )

    def __init__(
        self,
        receiver: Any,
        msg: Any,
        *,
        max_lock_renewal_seconds: int = DEFAULT_MAX_LOCK_RENEWAL_SECONDS,
        renewer_factory: Callable[[], Any] | None = None,
    ) -> None:
        self._receiver = receiver
        self._msg = msg
        self._max = max_lock_renewal_seconds
        self._renewer: Any = None
        self._renewer_factory = renewer_factory

    def start(self) -> None:
        if self._renewer is not None:
            return
        try:
            self._renewer = (self._renewer_factory or ManagedLock._new_auto_lock_renewer)()
            self._renewer.register(
                self._receiver,
                self._msg,
                max_lock_renewal_duration=self._max,
            )
            Counters.bump_counter("sb_lock.renewer_started")
        except Exception:
            Counters.bump_counter("sb_lock.renewer_construction_failed")
            ManagedLock._logger.warning(
                "ManagedLock.start: AutoLockRenewer setup failed", exc_info=True
            )
            self._renewer = None

    def close(self) -> None:
        if self._renewer is None:
            return
        try:
            self._renewer.close()
        except Exception:
            Counters.bump_counter("sb_lock.close_failed")
            ManagedLock._logger.warning("ManagedLock.close: renewer.close() raised", exc_info=True)
        finally:
            self._renewer = None

    def __enter__(self) -> ManagedLock:
        self.start()
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()
