# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""In-cluster preflight: the wiring checks a deployed worker cannot make
for itself, but which decide whether it will work at all.

Every check here corresponds to a way a chart install has actually failed
or could silently half-work. A worker that starts, logs "worker started",
and reports Ready can still be unable to create a worktree, unable to
authenticate any engine, or wired to a DSN that its own autoscaler cannot
resolve. None of those surface as a crash; they surface as work that
never gets done.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.infrastructure.engine.services.database_check import DatabaseCheck
from vibey.infrastructure.engine.services.database_security_checks import DatabaseSecurityChecks
from vibey.infrastructure.engine.services.interfaces.cluster_preflight_interface import (
    ClusterPreflightInterface,
)
from vibey.infrastructure.engine.services.interfaces.database_check_interface import (
    DatabaseCheckInterface,
)
from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
    DatabaseSecurityChecksInterface,
)
from vibey.infrastructure.engine.services.interfaces.engine_auth_check_interface import (
    EngineAuthCheckInterface,
)


class ClusterPreflight(ClusterPreflightInterface):
    """Every in-cluster wiring check, in the order ``vibey doctor --cluster`` prints them.

    The engine judgement is injected rather than built here: it is the one check
    that depends on how the worker was invoked, and the pod's environment does
    not carry that -- only the worker's command line does.
    """

    ENGINE_API_KEY_ENVS: Mapping[EngineId, tuple[str, ...]] = {
        EngineId.CLAUDELOOP: ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
        EngineId.CODEXLOOP: ("OPENAI_API_KEY", "AZURE_OPENAI_API_KEY", "CODEX_API_KEY"),
    }

    PROVIDER_ENGINES: Mapping[str, EngineId | None] = {
        "scripted": None,
        "claudeloop": EngineId.CLAUDELOOP,
        "gptossloop": None,
        "qwenloop": None,
    }

    _ALWAYS_RESOLVABLE = frozenset({"localhost"})

    @staticmethod
    def _resolves_beyond_namespace(host: str) -> bool:
        if host in ClusterPreflight._ALWAYS_RESOLVABLE:
            return True
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return "." in host
        return True

    @staticmethod
    def check_dsn_resolves_cluster_wide(dsn: str) -> ClusterCheck:
        """A bare Service name resolves only from inside its own namespace.

        The worker is in that namespace, so it never notices. KEDA's operator
        is not: it dials Postgres itself to evaluate the scaler query, and an
        unqualified DSN fails there and nowhere else. That is exactly how one
        shipped once.
        """
        host = urlsplit(dsn).hostname
        if host is None:
            return ClusterCheck("dsn-host", False, "DSN has no host component")
        if ClusterPreflight._resolves_beyond_namespace(host):
            return ClusterCheck("dsn-host", True, host)
        return ClusterCheck(
            "dsn-host",
            False,
            f"{host!r} is a bare name -- it resolves only inside this namespace. "
            "Readers outside it (KEDA's operator, notably) cannot. "
            "Use <service>.<namespace>.svc.<clusterDomain>.",
        )

    @staticmethod
    def check_not_root(uid: int) -> ClusterCheck:
        """The chart runs the pod as uid 10001 with allowPrivilegeEscalation
        false. Running as root means that security context was lost."""
        if uid == 0:
            return ClusterCheck("non-root", False, "running as root (uid 0)")
        return ClusterCheck("non-root", True, f"uid {uid}")

    @staticmethod
    def check_workspace_writable(workspace: Path) -> ClusterCheck:
        """BUILD phase work happens in real git worktrees the worker creates
        itself. A read-only or wrongly-owned volume fails at the first one,
        long after the pod reports Ready."""
        probe = workspace / ".vibey-preflight"
        try:
            probe.write_text("ok")
            probe.unlink()
        except OSError as exc:
            return ClusterCheck("workspace-writable", False, f"{workspace}: {exc}")
        return ClusterCheck("workspace-writable", True, str(workspace))

    def __init__(
        self,
        *,
        engine_auth: EngineAuthCheckInterface,
        database_security: DatabaseSecurityChecksInterface | None = None,
        database: DatabaseCheckInterface | None = None,
    ) -> None:
        self._engine_auth = engine_auth
        self._database = DatabaseCheck() if database is None else database
        self._database_security = (
            database_security if database_security is not None else DatabaseSecurityChecks()
        )

    async def run(
        self,
        *,
        dsn: str,
        workspace: Path,
        migrations_dir: Path,
        environ: Mapping[str, str],
        uid: int,
    ) -> tuple[ClusterCheck, ...]:
        checks: list[ClusterCheck] = [
            ClusterPreflight.check_dsn_resolves_cluster_wide(dsn),
            ClusterPreflight.check_not_root(uid),
            ClusterPreflight.check_workspace_writable(workspace),
            self._engine_auth.check(environ),
        ]
        checks.extend(
            await self._database.run(dsn, migrations_dir, security=self._database_security)
        )
        return tuple(checks)

    @staticmethod
    def all_ok(checks: Sequence[ClusterCheck]) -> bool:
        return all(c.ok for c in checks)
