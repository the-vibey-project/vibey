# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What a disk-fit check found (issue #1609)."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DiskFit:
    target: str
    required_bytes: int
    """Space the write needs, headroom included."""
    reserve_bytes: int
    """Space that must still be free after the write."""
    available_bytes: int | None
    """Free space on the target's filesystem, or None when it could not be read."""

    @property
    def fits(self) -> bool:
        """Unknown is not fit: an unread figure refuses."""
        if self.available_bytes is None:
            return False
        return self.required_bytes + self.reserve_bytes <= self.available_bytes
