# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from pathlib import Path

from vibey.infrastructure.gh.services.interfaces.release_surface_check_interface import (
    ReleaseSurfaceCheckInterface,
)


class ReleaseSurfaceCheck(ReleaseSurfaceCheckInterface):
    """A channel site holds one non-empty paper and one non-empty book (#1599, #155).

    Each download must be at the site's root, must hold something, and must be the only file
    of its name anywhere on the site: a second copy is a second paper or a second book.
    Whether a file is a well-formed PDF or EPUB is not judged here.
    """

    PAPER = ("paper.pdf", "paper.docx")
    BOOK = ("book.pdf", "book.epub", "book.docx", "book-print.html")

    def problems(self, site: Path, *, paper: bool, book: bool) -> tuple[str, ...]:
        expected = (self.PAPER if paper else ()) + (self.BOOK if book else ())
        found: list[str] = []
        for name in expected:
            published = site / name
            if not published.is_file():
                found.append(f"{name} is missing")
            elif not published.stat().st_size:
                found.append(f"{name} is empty")
            others = sorted(
                path.relative_to(site).as_posix() for path in site.rglob(name) if path != published
            )
            if others:
                found.append(f"more than one {name}: {', '.join(others)}")
        return tuple(found)
