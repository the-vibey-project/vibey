# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import Final


class QueuePriorityGrant:
    """Where a queue-priority grant comes from, and who is asking (ADR-0054, 12.j).

    The grant is read from the project's own reviewed configuration: `vibey.toml` at the
    root of the repository the project record names -- the path `bootstrap` resolves for
    the project's worker -- and nowhere else. Not the working directory, and not a path the
    caller chooses: a grant a caller can point at is a grant the caller writes.

    The operator is the account that owns that file (or, with no file, the repository
    root): the process's uid against the file's owner, a check the operating system makes,
    not a claim anyone types (SD-01 §2). The account's name comes from the password
    database, never from `$USER`, which the caller sets for itself.
    """

    CONFIG_NAME: Final = "vibey.toml"

    """The reviewed configuration's name at a project's repository root. The one place a
file name is fixed (12.h): a tool must find its configuration before it can read it."""
