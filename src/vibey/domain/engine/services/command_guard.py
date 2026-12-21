# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from vibey.domain.engine.models.blocked_match import BlockedMatch
from vibey.domain.engine.services.interfaces.command_guard_interface import CommandGuardInterface


class CommandGuard(CommandGuardInterface):
    """Destructive-command prevention guard (Milestone 9 task 9.2) and its typed classifier.

    Two layers, both pure (no I/O, no clock; `shlex` and `posixpath` only):

    - `scan_command` / `CommandSecurityPolicy` -- the original fixed table of regexes (hard reset,
      force push, root `rm -rf`, `mkfs`, `dd of=/dev/`, `DROP TABLE`, ...). Kept as it was.
    - `CommandClassifier` -- the same table plus the checks that need to know where the run is
      allowed to write: a recursive `rm` of a path outside the worktree, a redirect, `tee`, `cp`
      or `mv` that writes outside it, and downloaded code piped into a shell. It returns a typed
      `CommandVerdict` instead of raising.

    **What this is not.** A classifier over a command's text is a tripwire for the unambiguous
    cases, not a sandbox: `eval`, `base64 -d | sh`, a script that does the deleting, or a path built
    by a variable defeats it. The enforcement boundary for a model's shell is the isolation level
    (container, ADR-0026's non-root worker) and the engine runner's own tool gate. Wiring this where
    a loop engine's shell tool is mediated is the runner's, not vibey's: see
    `docs/plans/safety-net.md`.
    """

    _DESTRUCTIVE_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = (
        (
            "GIT_HARD_RESET",
            "Destructive git hard reset loses uncommitted changes",
            re.compile(r"\bgit\s+reset\s+--hard\b", re.IGNORECASE),
        ),
        (
            "GIT_FORCE_PUSH",
            "Destructive git force push can overwrite upstream history",
            re.compile(
                r"\bgit\s+push\s+.*(--force|-f\b|--force-with-lease)",
                re.IGNORECASE,
            ),
        ),
        (
            "GIT_DELETE_MAIN",
            "Destructive git branch deletion on main or master",
            re.compile(
                r"\bgit\s+branch\s+(-D|-d)\s+(main|master)\b",
                re.IGNORECASE,
            ),
        ),
        (
            "FS_ROOT_RM",
            "Destructive root / home recursive delete",
            re.compile(
                r"\brm\s+-(rf|fr|r|f)*\s*(/|/\*|~|~/|\*)\s*($|\s)",
                re.IGNORECASE,
            ),
        ),
        (
            "FS_MKFS",
            "Filesystem formatting command",
            re.compile(r"\b(mkfs(\.[a-z0-9]+)?)\s+", re.IGNORECASE),
        ),
        (
            "FS_RAW_DD",
            "Raw disk overwrite with dd",
            re.compile(r"\bdd\s+.*of=/dev/", re.IGNORECASE),
        ),
        (
            "FS_CHMOD_ROOT",
            "Recursive permission modification on root",
            re.compile(r"\bchmod\s+-R\s+[0-7]+\s+/\s*($|\s)", re.IGNORECASE),
        ),
        (
            "SYS_POWER",
            "System power / reboot command",
            re.compile(r"\b(shutdown|reboot|poweroff|init\s+[06])\b", re.IGNORECASE),
        ),
        (
            "SYS_FORK_BOMB",
            "Shell fork bomb pattern",
            re.compile(r":\(\)\s*\{\s*:\|:&\s*\};:", re.IGNORECASE),
        ),
        (
            "SQL_DROP_DATABASE",
            "Destructive SQL DROP DATABASE",
            re.compile(r"\bDROP\s+DATABASE\b", re.IGNORECASE),
        ),
        (
            "SQL_DROP_TABLE",
            "Destructive SQL DROP TABLE",
            re.compile(r"\bDROP\s+TABLE\b", re.IGNORECASE),
        ),
    )

    @staticmethod
    def scan_command(command: Sequence[str] | str) -> BlockedMatch | None:
        """Scans a command string or argv sequence against destructive rules."""
        cmd_str = command if isinstance(command, str) else " ".join(command)
        cmd_str = cmd_str.strip()

        for rule_id, desc, pattern in CommandGuard._DESTRUCTIVE_RULES:
            if pattern.search(cmd_str):
                return BlockedMatch(command=cmd_str, rule_id=rule_id, description=desc)
        return None

    _PIPE_TO_SHELL: Final = re.compile(
        r"\b(curl|wget)\b[^|;&\n]*\|\s*(sudo\s+)?(\S*/)?(ba|z|da|k|a)?sh\b", re.IGNORECASE
    )

    _SEGMENT_BREAK: Final = re.compile(r"&&|\|\||;|\n")

    _WRAPPERS: Final = frozenset({"sudo", "command", "exec", "nohup", "time", "env"})

    _SAFE_SINKS: Final = frozenset({"/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty"})

    _WRITING_COMMANDS: Final = frozenset({"cp", "mv", "install", "ln", "rsync"})
