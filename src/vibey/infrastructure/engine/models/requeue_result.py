# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""One granted dead letter, and the request that now carries it."""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class RequeueResult:
    dead_letter_id: UUID
    surface: str
    operation: str
    op_id: str
    request_id: str
    """The grant's new request id, not the parked one."""
