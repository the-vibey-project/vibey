# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.vibey_error import VibeyError


class RoleSeparationRefused(VibeyError):
    """The application role cannot be guarded: it is the owner, a member of the owner,
    or a superuser. Granting or revoking anything would change nothing."""

    def __init__(self, app_role: str, reason: str) -> None:
        self.app_role = app_role
        super().__init__(
            f"refusing to reconcile grants for {app_role!r}: {reason}. VIBEY_PG_URL must "
            "name a role that neither owns the schema nor is a superuser "
            "(docs/reference/configuration.md#database-roles)"
        )
