# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os

import structlog


class WorktreeFiles:
    """Files the host reads and writes in a worktree that a container session can write.

    At `container` isolation the engine runs in a container with the worktree mounted read-write,
    so every file the host then reads from it (`events.jsonl`, `meta.json`, `stop-summary.md`,
    `snapshots/latest.json`) and every directory it writes into (the plan, the inbox, the
    diagnostics) is the session's to shape. A session that replaces one with a symlink to a host
    path would make the host read that path as the engine's answer, or write into it.

    `ContainedFiles` therefore never lets the kernel follow a link inside the worktree. It opens the
    worktree root, then each path component relative to the one before (`openat`) with
    `O_NOFOLLOW`, so a link at any depth is refused and nothing can be swapped between a check and
    the open. A path outside the worktree, a symlink, and anything that is not a regular file is an
    `UntrustedPathError`. `PlainFiles` is the same interface over ordinary paths, for worktree
    isolation, where the engine runs as the worker's own user and a link grants it nothing new.
    """

    logger = structlog.get_logger(__name__)

    _DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
