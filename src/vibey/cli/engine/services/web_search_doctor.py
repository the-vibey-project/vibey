# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The web-search lines `vibey doctor` and `vibey acp`'s doctor step print.

Two lines in doctor's `MARK name detail` grammar, so `vibey doctor --json` reads them as checks
(no new key in its document):

    PASS web-search                 local SearXNG answering at http://127.0.0.1:8080
    UNKNOWN web-search-backup       no Brave backup configured (optional: ...)

- `web-search`: whether a SearXNG answers at the configured address and proves it is one (a
  bounded GET of its `/config`, which sends no query and no secret; `SearxngBackend.health`),
  and, when `VIBEY_SEARXNG_INSTANCE` is set, the expected one. Not answering, or something else
  answering, is a `WARN` with the fix, never a `FAIL`: vibey still runs, its searches fail (or go
  to the Brave backup) until it does. A search setting the worker would refuse to start with is
  the one `FAIL`.
- `web-search-backup`: whether a Brave key is configured, and by which variable; never the key.
- `searxng` (ADR-0102): the SearXNG vibey installs itself -- not installed (`WARN`, with the
  command that installs it), the person's own (`UNKNOWN`), or vibey's: its image, its unit and
  whether it answers as vibey's own (`PASS`, else `WARN` with the first thing wrong). It runs a
  container runtime command (an image inspect) only once vibey has installed one.
- `web-tools` (ADR-0102, Task 9b): whether the hub serves `vibey_search` and `vibey_fetch` to
  the agent principal, and the `[web]` budgets (`cli/web_tools_doctor.py`). Added last.

The URL is shown without credentials, query or fragment, and every detail is cleaned as a raised
check's message is (`DoctorChecks.cleaned`). The section never raises.

Declared by `interfaces/web_search_doctor_interface.py` (ADR-0016).
"""

from __future__ import annotations

import functools
import os
from collections.abc import Callable, Mapping
from typing import Any, Final

from vibey.application.engine.services.doctor_checks import DoctorChecks
from vibey.cli.engine.services.interfaces.web_search_doctor_interface import (
    WebSearchDoctorInterface,
)
from vibey.domain.engine.models.config_error import ConfigError
from vibey.infrastructure.engine.models.web_search_settings import WebSearchSettings
from vibey.infrastructure.engine.services.guarded_opener import GuardedOpener
from vibey.infrastructure.engine.services.search import Search
from vibey.infrastructure.engine.services.searxng_backend import SearxngBackend


class WebSearchDoctor(WebSearchDoctorInterface):
    """Declared by `interfaces/web_search_doctor_interface.py::WebSearchDoctorInterface`."""

    NAME: Final = "web-search"

    BACKUP_NAME: Final = "web-search-backup"

    _WIDTH: Final = 26

    def __init__(
        self,
        *,
        environ: Callable[[], Mapping[str, str]] | None = None,
        opener: Callable[..., Any] | None = None,
        searxng: Callable[[], str] | None = None,
        web_tools: Callable[[], str] | None = None,
    ) -> None:
        self._environ = environ if environ is not None else self._process_environment
        self._opener = opener
        self._searxng = searxng
        self._web_tools = web_tools

    def doctor_lines(self) -> tuple[list[str], bool]:
        try:
            return self._lines()
        except Exception as exc:  # noqa: BLE001 - the section never breaks doctor
            reason = DoctorChecks.cleaned(f"{type(exc).__name__}: {exc}")
            return [
                f"UNKNOWN {WebSearchDoctor.NAME:<{WebSearchDoctor._WIDTH}} could not check web search ({reason})"
            ], True

    def _lines(self) -> tuple[list[str], bool]:
        try:
            settings = WebSearchSettings.from_environment(self._environ())
        except ConfigError as exc:
            return [
                f"FAIL {WebSearchDoctor.NAME:<{WebSearchDoctor._WIDTH}} {DoctorChecks.cleaned(str(exc), limit=400)}"
            ], False
        where = DoctorChecks.cleaned(Search.display_url(settings.searxng_url))
        kind = (
            "local SearXNG"
            if GuardedOpener.is_loopback(settings.searxng_url)
            else "SearXNG (not on this machine: queries leave it)"
        )
        down = SearxngBackend(
            settings.searxng_url,
            timeout_seconds=settings.timeout_seconds,
            opener=self._opener,
            instance=settings.searxng_instance,
        ).health()
        if down is None:
            expected = " (the expected instance)" if settings.searxng_instance else ""
            local = f"PASS {WebSearchDoctor.NAME:<{WebSearchDoctor._WIDTH}} {kind} answering at {where}{expected}"
        elif SearxngBackend.is_impostor(down):
            who, _, why = down.partition(" listening there ")
            local = (
                f"WARN {WebSearchDoctor.NAME:<{WebSearchDoctor._WIDTH}} {who} listening at {where} {DoctorChecks.cleaned(why)}:"
                " vibey will not use its answers; stop it, or run SearXNG elsewhere and point"
                f" {Search.SEARXNG_URL_ENV} there"
            )
        else:
            local = (
                f"WARN {WebSearchDoctor.NAME:<{WebSearchDoctor._WIDTH}} {kind} not answering at {where}"
                f" ({DoctorChecks.cleaned(down)}): start SearXNG there with its JSON format"
                f" enabled, or point {Search.SEARXNG_URL_ENV} at yours; until then vibey's searches"
                " fail, or go to Brave when a backup key is set"
            )
        backup = (
            f"PASS {WebSearchDoctor.BACKUP_NAME:<{WebSearchDoctor._WIDTH}} Brave backup configured via {settings.brave_key_env}:"
            " asked only when the local SearXNG fails, and never given to an engine session"
            if settings.brave_key_env is not None
            else f"UNKNOWN {WebSearchDoctor.BACKUP_NAME:<{WebSearchDoctor._WIDTH}} no Brave backup configured (optional:"
            f" {Search.BRAVE_KEY_ENV} or {Search.BRAVE_KEY_ALIAS_ENV}; used only when the local SearXNG fails)"
        )
        lines = [local, backup]
        if self._searxng is not None:
            lines.append(self._searxng())  # added after the two lines that were always there
        if self._web_tools is not None:
            lines.append(self._web_tools())  # and the hub's web tools after that
        return lines, True

    @staticmethod
    def _process_environment() -> Mapping[str, str]:
        return os.environ

    @staticmethod
    def _searxng_line() -> str:
        """`vibey searxng`'s doctor line, imported when doctor asks for it."""
        # Module-level function so the `vibey searxng` composition is imported only when asked.
        from vibey.cli.engine.services.searxng_command import SearxngCommand

        return SearxngCommand.searxng_command().doctor_line()

    @staticmethod
    def _web_tools_line() -> str:
        """The `web-tools` line, imported when doctor asks for it."""
        # Module-level function so the hub's settings are imported only when asked.
        from vibey.cli.engine.services.web_tools_doctor import WebToolsDoctor

        return WebToolsDoctor.web_tools_doctor().line()

    @classmethod
    @functools.cache
    def web_search_doctor(cls) -> WebSearchDoctor:
        return WebSearchDoctor(
            searxng=WebSearchDoctor._searxng_line, web_tools=WebSearchDoctor._web_tools_line
        )

    """The section as `vibey doctor` and `vibey acp` run it: this process's environment, probed
through the guarded opener."""
