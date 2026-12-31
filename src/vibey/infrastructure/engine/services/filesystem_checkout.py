# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The project checkout DECOMPOSE judges a plan's file references against.

The checkout is the project's own working tree (`project.repo_path`), read through an
existence check and nothing else: the plan-reference rule only needs to know whether a
path is there. The working tree rather than a git ref, deliberately -- a file present
but untracked counts as present, so the rule can only miss a reference, never invent
one (`vibey.domain.engine.services.plan_references`).
"""

from pathlib import Path
from typing import Final

from vibey.infrastructure.engine.services.interfaces.filesystem_checkout_interface import (
    FilesystemCheckoutInterface,
)


class FilesystemCheckout(FilesystemCheckoutInterface):
    """A checkout on disk, answering whether a checkout-relative path exists in it."""

    MAX_READ_CHARS: Final = 65_536

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    @property
    def root(self) -> Path:
        return self._root

    def exists(self, path: str) -> bool:
        target = self._inside(path)
        return target is not None and target.exists()

    def read_text(self, path: str) -> str | None:
        target = self._inside(path)
        if target is None or not target.is_file():
            return None
        try:
            with target.open(encoding="utf-8", errors="replace") as handle:
                return handle.read(FilesystemCheckout.MAX_READ_CHARS)
        except OSError:
            return None

    def _inside(self, path: str) -> Path | None:
        target = (self._root / path).resolve()
        if target != self._root and self._root not in target.parents:
            return None
        return target
