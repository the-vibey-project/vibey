# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.supervisor import Supervisor
from vibey.domain.engine.services.interfaces.env_file_parser_interface import EnvFileParserInterface


class EnvFileParser(EnvFileParserInterface):
    """Declared by `interfaces/supervisor_interface.py::EnvFileParserInterface`.

    `KEY=VALUE` lines. Blank lines and lines starting with `#` are skipped, a leading
    `export ` is allowed, and one pair of matching single or double quotes around a
    value is removed. Nothing is expanded: `$HOME` stays `$HOME`, so the file means the
    same thing whichever service manager starts the process."""

    def parse(self, text: str) -> dict[str, str]:
        found: dict[str, str] = {}
        for number, raw in enumerate(text.splitlines(), start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line.removeprefix("export ").lstrip()
            key, equals, value = line.partition("=")
            key = key.strip()
            if not equals or not Supervisor._NAME.fullmatch(key):
                # The line itself is never quoted back: it may hold a secret.
                raise ValueError(f"line {number}: expected KEY=VALUE with a shell-style name")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            found[key] = value
        return found
