# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.local_database import LocalDatabase
from vibey.domain.engine.models.pg_pass_entry import PgPassEntry
from vibey.domain.engine.services.interfaces.pg_pass_interface import PgPassInterface


class PgPass(PgPassInterface):
    """Reads and adds lines of libpq's password file, in its own format."""

    def entries(self, text: str) -> tuple[PgPassEntry, ...]:
        """Every well-formed line, in order. Comments, blanks and short lines are skipped,
        as libpq skips them."""
        found: list[PgPassEntry] = []
        for line in text.splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            fields = self._split(line)
            if len(fields) != LocalDatabase._FIELDS:
                continue
            found.append(PgPassEntry(*fields))
        return tuple(found)

    def password_for(self, text: str, host: str, port: int, database: str, user: str) -> str | None:
        """The password libpq would use: the first line that matches, or None."""
        wanted = (host, str(port), database, user)
        for entry in self.entries(text):
            have = (entry.host, str(entry.port), entry.database, entry.user)
            if all(field in ("*", value) for field, value in zip(have, wanted, strict=True)):
                return entry.password
        return None

    def with_entry(self, text: str, entry: PgPassEntry) -> str:
        """`text` with `entry` appended as its last line."""
        line = ":".join(
            self._escape(str(field))
            for field in (entry.host, entry.port, entry.database, entry.user, entry.password)
        )
        if text and not text.endswith("\n"):
            text += "\n"
        return f"{text}{line}\n"

    @staticmethod
    def _escape(field: str) -> str:
        return field.replace("\\", "\\\\").replace(":", "\\:")

    @staticmethod
    def _split(line: str) -> list[str]:
        fields: list[str] = []
        current: list[str] = []
        escaped = False
        for ch in line:
            if escaped:
                current.append(ch)
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == ":" and len(fields) < LocalDatabase._FIELDS - 1:
                fields.append("".join(current))
                current = []
            else:
                current.append(ch)
        fields.append("".join(current))
        return fields
