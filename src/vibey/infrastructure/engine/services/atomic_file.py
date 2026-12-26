# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""Replace a file whole (issue #452)."""

import os
import tempfile
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.atomic_file_interface import (
    AtomicFileInterface,
)


class AtomicFile(AtomicFileInterface):
    """Writes a temporary file beside the target (mode 0o600) and renames it over, so a reader
    outside the lock sees the old bytes or the new ones, never half of either."""

    def write(self, path: Path, data: bytes) -> None:
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)
