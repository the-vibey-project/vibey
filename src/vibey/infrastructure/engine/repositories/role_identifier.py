from vibey.infrastructure.engine.repositories.interfaces.role_identifier_interface import (
    RoleIdentifierInterface,
)

# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).


class RoleIdentifier(RoleIdentifierInterface):
    """Quotes a role or relation name for DDL, which cannot take bind parameters.

    Declared by `interfaces/ledger_guard_interface.py`.
    """

    @staticmethod
    def quote(name: str) -> str:
        if not name or "\x00" in name:
            raise ValueError(f"not a usable identifier: {name!r}")
        return '"' + name.replace('"', '""') + '"'
