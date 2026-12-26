# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""A run's coverage data, kept with its record and restored for a later report (issue #454)."""

import os
import tempfile
from pathlib import Path

from vibey.infrastructure.engine.services.interfaces.coverage_data_keeper_interface import (
    CoverageDataKeeperInterface,
)


class CoverageDataKeeper(CoverageDataKeeperInterface):
    def keep(self, *, data_file: Path, keep_dir: Path) -> Path | None:
        """A private copy beside the record, or None when the run wrote no data."""
        if not data_file.exists():
            return None
        kept = keep_dir / "coverage"
        self._copy(data_file, kept)
        return kept

    def restore(self, *, kept: Path | None, cwd: Path) -> bool:
        """Put the kept data back at `<cwd>/.coverage`, so a later report reads the run that
        answered."""
        if kept is None or not kept.exists():
            return False
        self._copy(kept, cwd / ".coverage")
        return True

    @staticmethod
    def _copy(source: Path, target: Path) -> None:
        # mkstemp creates the file 0o600; the replace is atomic.
        fd, temporary = tempfile.mkstemp(dir=target.parent, prefix=".tmp-coverage-")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(source.read_bytes())
            os.replace(temporary, target)
        finally:
            Path(temporary).unlink(missing_ok=True)
