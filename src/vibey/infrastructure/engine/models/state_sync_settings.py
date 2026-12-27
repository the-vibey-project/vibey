# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Where `vibey state` syncs to, with what, and from which database (ADR-0086).

Every setting is an environment variable, `VIBEY_STATE_*`, with the default
`StateSyncSettings` declares (docs/reference/configuration.md#state-sync):

- `VIBEY_STATE_REPOSITORY` -- OWNER/NAME; empty: the working directory's GitHub repository.
- `VIBEY_STATE_BRANCH` -- the branch the sealed state lives on (`vibey-state`).
- `VIBEY_STATE_PATH` -- the file on that branch (`state.vibey`).
- `VIBEY_STATE_PG_URL` -- the database to sync; empty: `VIBEY_PG_URL`. The sync writes every
  synced table, so this role needs more than the application role's grants (ADR-0055):
  give it its own DSN rather than widening the one the worker holds.
- `VIBEY_STATE_KEY` -- the key itself; empty: the keychain, then `VIBEY_STATE_KEY_FILE`.
- `VIBEY_STATE_KEY_FILE` -- empty: `$XDG_CONFIG_HOME/vibey/state.key`.
- `VIBEY_STATE_CONFLICTS` -- `table=rule,...` over the declared rules
  (`vibey.domain.engine.services.state_sync_support.StateSyncSupport.TABLES`): `newest`, `mine`, `theirs` or `refuse`.
- `VIBEY_STATE_ATTEMPTS` -- how many times one sync starts again when an end moved (5).
"""

from dataclasses import dataclass

from vibey.domain.engine.services.table_spec import TableSpec


@dataclass(frozen=True)
class StateSyncSettings:
    """Declared by `interfaces/settings_interface.py::StateSyncSettings`."""

    repository: str = ""
    branch: str = "vibey-state"
    path: str = "state.vibey"
    pg_url: str = ""
    key: str = ""
    key_file: str = ""
    tables: tuple[TableSpec, ...] = ()
    attempts: int = 5
