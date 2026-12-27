# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.infrastructure.engine.models.auth_verdict import AuthVerdict
from vibey.infrastructure.engine.models.cluster_check import ClusterCheck
from vibey.infrastructure.engine.repositories.ledger_guard_inspector import (
    LedgerGuardInspector,
    OwnedConnection,
)
from vibey.infrastructure.engine.repositories.local_auth_probe import LocalAuthProbe
from vibey.infrastructure.engine.services.interfaces.database_security_checks_interface import (
    DatabaseSecurityChecksInterface,
)
from vibey.infrastructure.engine.services.interfaces.ledger_guard_inspector_interface import (
    LedgerGuardInspectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_auth_probe_interface import (
    LocalAuthProbeInterface,
)


class DatabaseSecurityChecks(DatabaseSecurityChecksInterface):
    """The two database checks of ADR-0055, shared by `vibey doctor` and its --cluster
    sweep: can the application's role rewrite the ledger, and can anyone connect as a
    role that could without a password."""

    def __init__(
        self,
        *,
        inspector: LedgerGuardInspectorInterface | None = None,
        probe: LocalAuthProbeInterface | None = None,
    ) -> None:
        self._inspector = inspector if inspector is not None else LedgerGuardInspector()
        self._probe = probe if probe is not None else LocalAuthProbe()

    async def run(self, conn: OwnedConnection, dsn: str) -> tuple[ClusterCheck, ...]:
        guard = await self._inspector.inspect(conn)
        finding = await self._probe.probe(conn, dsn)
        return (
            ClusterCheck("ledger-guard", guard.in_force, guard.describe()),
            ClusterCheck(
                "local-auth",
                finding.verdict is not AuthVerdict.FAIL,
                finding.detail,
                unknown=finding.verdict is AuthVerdict.UNKNOWN,
            ),
        )
