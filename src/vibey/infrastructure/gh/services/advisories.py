# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import UTC, date, datetime
from typing import Any

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.advisories_interface import AdvisoriesInterface


class Advisories(AdvisoriesInterface):
    """Gate a change on its npm advisories, less the declared, expiring exceptions (`[advisories]`).

    `npm audit --audit-level=high` fails on every advisory at high or worse, and has one answer to
    an advisory nobody can fix yet: fail every pull request until a patched release exists. That
    is how GHSA-86w9-cpqp-85rv stopped CI on 2026-10-01 -- node-forge 1.4.0, the latest release,
    reached only through Expo's developer CLI -- and the only ways round it the tool offers are a
    breaking downgrade it calls a fix, or dropping the gate.

    This keeps the gate for everything nobody has decided about. An advisory with no fix can be
    excepted in `[advisories] exceptions_file`, by a reviewed entry that names the advisory, the
    package and the workspace, records why the vulnerable code is not reached, and expires within
    `max_exception_days`. Nothing is skipped silently: every run prints each exception it honours
    and until when, and an exception fails the check the moment it expires, stops matching
    anything (so it is removed, not left to rot), or its package gets a patched release (so the
    fix replaces it). The one way an exception outlives a patched release is `fix_unreachable`: no
    package that depends on it accepts the fix (a major version above every dependent's range, as
    with `@azure/msal-node` under `@vscode/vsce`), the entry says who pins what, and the gate checks
    that the package is dev-only in the lockfile. A package that ships is never given that. A report the check cannot account for -- npm erroring, an unknown format, a
    package at the audit level with no advisory behind it -- is refused, never passed. The one
    opt-in exception is `[advisories] on_unavailable = "warn"`: when the advisory service itself
    cannot be reached, the workspace is reported unaudited in a warning instead of blocking.
    """

    _GHSA = re.compile(r"GHSA(?:-[0-9a-z]{4}){3}")

    _RANK = {
        severity: rank
        for rank, severity in enumerate(("info", *InfrastructureGhConfig.AUDIT_LEVELS))
    }

    _REQUIRED = ("advisory", "package", "workspace", "reason", "added", "expires", "retire_when")

    _OPTIONAL = ("upstream", "fix_unreachable")

    _LOCKFILE = "package-lock.json"

    _UNAVAILABLE_MARKERS = (
        "network timeout",
        "timed out",
        "timeout",
        "econnreset",
        "etimedout",
        "eai_again",
        "enotfound",
        "econnrefused",
        "enetunreach",
        "ehostunreach",
        "socket hang up",
        "audit endpoint returned an error",
        "service unavailable",
    )

    @staticmethod
    def _today() -> date:
        """Today in UTC, the clock CI runs on. A function, not a method: it is the default for an
        injected clock, which a class attribute would bind as a method."""
        return datetime.now(UTC).date()

    @staticmethod
    def _service_unavailable(report: Mapping[str, Any], stderr: str) -> str | None:
        """The reason npm could not reach the advisory service, or `None` when it answered.

        npm has no single error shape here: its JSON error object may carry the cause in
        `message`, `error.code` or `error.detail`, and sometimes only stderr says what happened.
        """
        error = report.get("error")
        parts: list[object] = [report.get("message"), stderr]
        if isinstance(error, Mapping):
            parts += [error.get("summary"), error.get("detail"), error.get("code")]
            status = error.get("statusCode")
            if isinstance(status, int) and status >= 500:
                return f"the advisory service answered HTTP {status}"
        else:
            parts.append(error)
        text = " ".join(str(part).strip() for part in parts if part)
        if not any(marker in text.lower() for marker in Advisories._UNAVAILABLE_MARKERS):
            return None
        message = report.get("message")
        reason = message.strip() if isinstance(message, str) else ""
        return (reason or text).strip()[:500]
