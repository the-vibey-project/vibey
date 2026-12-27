# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID

from vibey.domain.engine.services.session_principal import SessionPrincipal


@dataclass(frozen=True, slots=True)
class SessionGrant:
    """One engine session's web-only hub principal, as the worker holds it (SP-LOOPS Phase 6,
    R1, R4): where its token file is, the principal it names, and the digest the hub knows it
    by. The token itself is never a field: the session reads it from `token_file`. The digest
    is left out of the repr as well, so neither a log line nor a traceback shows it."""

    token_file: Path
    principal: SessionPrincipal
    digest: str = field(repr=False)

    @property
    def name(self) -> str:
        """The principal's name, `session:<run id>`: what the hub records and budgets by."""
        return self.principal.name

    @property
    def run_id(self) -> UUID:
        """The engine run the session belongs to."""
        return self.principal.run_id

    @property
    def expires_at(self) -> float:
        """When the hub stops honouring the token, if it was not revoked first."""
        return self.principal.expires_at
