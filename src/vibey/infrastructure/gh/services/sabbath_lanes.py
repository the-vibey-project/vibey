# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
from collections.abc import Sequence
from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.sabbath_lanes_interface import (
    SabbathLanesInterface,
)
from vibey.infrastructure.gh.services.sabbath_guard import SabbathGuard


class SabbathLanes(SabbathLanesInterface):
    """Lanes paused for the Sabbath, each with the command that resumes it."""

    def __init__(self, directory: Path, *, run: SabbathGuard.Runner = SabbathGuard._run) -> None:
        self._dir = directory
        self._run = run

    def register(self, name: str, command: Sequence[str], cwd: str | None = None) -> Path:
        if SabbathGuard._LANE_NAME.fullmatch(name) is None:
            raise ValueError(f"lane name {name!r} must be letters, digits, '.', '_' or '-'")
        if not command:
            raise ValueError("a paused lane needs the command that resumes it")
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._dir / f"{name}.json"
        body = {"name": name, "command": list(command), "cwd": cwd}
        partial = path.with_name(f".{path.name}.partial")
        partial.write_text(json.dumps(body) + "\n", encoding="utf-8")
        os.replace(partial, path)
        return path

    def pending(self) -> list[tuple[str, list[str], str | None]]:
        if not self._dir.is_dir():
            return []
        found = []
        for path in sorted(self._dir.glob("*.json")):
            try:
                body = json.loads(path.read_text(encoding="utf-8"))
                found.append(
                    (str(body["name"]), [str(a) for a in body["command"]], body.get("cwd"))
                )
            except (OSError, ValueError, KeyError, TypeError):
                found.append((path.stem, [], None))
        return found

    def resume(self) -> list[str]:
        """Run every paused lane's resume command; forget a lane only once it succeeded."""
        lines = []
        for name, command, cwd in self.pending():
            if not command:
                lines.append(f"lane {name}: unreadable registration, left in place")
                continue
            code, out = self._run(command, cwd)
            if code == 0:
                (self._dir / f"{name}.json").unlink(missing_ok=True)
                lines.append(f"lane {name}: resumed")
            else:
                tail = out.splitlines()[-1] if out else ""
                lines.append(f"lane {name}: resume exited {code}, kept for the next beat: {tail}")
        return lines
