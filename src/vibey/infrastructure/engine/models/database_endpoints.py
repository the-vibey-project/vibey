# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass
from typing import ClassVar
from urllib.parse import unquote, urlsplit


@dataclass(frozen=True, slots=True)
class DatabaseEndpoints:
    """The application role's DSN. Declared by `interfaces/ledger_guard_interface.py`.

    Deliberately nothing of the owner's: only `vibey migrate` reads
    `VIBEY_PG_MIGRATE_URL` (`MIGRATE_ENV`), so no process that runs engine sessions or
    gate commands -- model-chosen shell commands -- ever holds it (review of #1100).
    """

    APP_ENV: ClassVar[str] = "VIBEY_PG_URL"
    MIGRATE_ENV: ClassVar[str] = "VIBEY_PG_MIGRATE_URL"

    app_url: str

    @property
    def app_role(self) -> str | None:
        """The role `app_url` names, when it names one (a DSN may leave it to PGUSER)."""
        user = urlsplit(self.app_url).username
        return unquote(user) if user else None

    @property
    def app_password(self) -> str | None:
        password = urlsplit(self.app_url).password
        return unquote(password) if password else None
