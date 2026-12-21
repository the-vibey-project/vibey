# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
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

import posixpath
import re
import shlex
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Final


@dataclass(slots=True, frozen=True)
class BlockedMatch:
    command: str
    rule_id: str
    description: str


class DestructiveCommandBlocked(Exception):
    def __init__(self, match: BlockedMatch) -> None:
        super().__init__(
            f"Blocked destructive command [{match.rule_id}]: "
            f"'{match.command}' ({match.description})"
        )
        self.match = match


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


def scan_command(command: Sequence[str] | str) -> BlockedMatch | None:
    """Scans a command string or argv sequence against destructive rules."""
    cmd_str = command if isinstance(command, str) else " ".join(command)
    cmd_str = cmd_str.strip()

    for rule_id, desc, pattern in _DESTRUCTIVE_RULES:
        if pattern.search(cmd_str):
            return BlockedMatch(command=cmd_str, rule_id=rule_id, description=desc)
    return None


class CommandSecurityPolicy:
    """Security policy enforcement for commands executed in engine/worktree contexts."""

    def __init__(self) -> None:
        pass

    def is_allowed(self, command: Sequence[str] | str) -> bool:
        return scan_command(command) is None

    def check_command(self, command: Sequence[str] | str) -> None:
        match = scan_command(command)
        if match is not None:
            raise DestructiveCommandBlocked(match)


class CommandSeverity(StrEnum):
    """Why a command is blocked, as a caller that must report or route it needs to say."""

    DESTRUCTIVE = "destructive"
    """It destroys state that cannot be recovered from inside the run."""
    ESCAPES_SCOPE = "escapes_scope"
    """It writes or deletes outside the worktree the run was given."""
    UNTRUSTED_CODE = "untrusted_code"
    """It runs code fetched at that moment, unread."""


@dataclass(slots=True, frozen=True)
class CommandVerdict:
    """What `CommandClassifier.classify` decides about one command line."""

    command: str
    allowed: bool
    rule_id: str | None = None
    severity: CommandSeverity | None = None
    description: str | None = None

    def blocked_match(self) -> BlockedMatch | None:
        """The verdict as the original guard's `BlockedMatch`, or None when allowed."""
        if self.allowed or self.rule_id is None or self.description is None:
            return None
        return BlockedMatch(
            command=self.command, rule_id=self.rule_id, description=self.description
        )


_PIPE_TO_SHELL: Final = re.compile(
    r"\b(curl|wget)\b[^|;&\n]*\|\s*(sudo\s+)?(\S*/)?(ba|z|da|k|a)?sh\b", re.IGNORECASE
)
_SEGMENT_BREAK: Final = re.compile(r"&&|\|\||;|\n")
_WRAPPERS: Final = frozenset({"sudo", "command", "exec", "nohup", "time", "env"})
_SAFE_SINKS: Final = frozenset({"/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty"})
_WRITING_COMMANDS: Final = frozenset({"cp", "mv", "install", "ln", "rsync"})


class CommandClassifier:
    """Classifies a shell command line against the destructive table and a worktree scope.

    Declared by `interfaces/command_guard_interface.py::CommandClassifierInterface`.

    With a `worktree_root` it also knows where writes may land: the root, and any of
    `allowed_roots` (a scratch directory a run is given), plus `/dev/null` and the standard
    streams. Without one it can only apply the original table. A path it cannot prove is
    inside (`~`, `$HOME`, any `$variable`) counts as outside: the classifier errs toward the
    tripwire, and a caller that wants a command through says so by naming the root.
    """

    def __init__(
        self, *, worktree_root: str | None = None, allowed_roots: Sequence[str] = ()
    ) -> None:
        self._root = posixpath.normpath(worktree_root) if worktree_root is not None else None
        self._scope = (
            (self._root, *(posixpath.normpath(root) for root in allowed_roots))
            if self._root is not None
            else ()
        )

    def classify(self, command: Sequence[str] | str) -> CommandVerdict:
        text = (command if isinstance(command, str) else " ".join(command)).strip()
        legacy = scan_command(text)
        if legacy is not None:
            return self._blocked(
                text, legacy.rule_id, CommandSeverity.DESTRUCTIVE, legacy.description
            )
        if _PIPE_TO_SHELL.search(text):
            return self._blocked(
                text,
                "NET_PIPE_TO_SHELL",
                CommandSeverity.UNTRUSTED_CODE,
                "Downloaded code piped straight into a shell",
            )
        if self._scope:
            for segment in _SEGMENT_BREAK.split(text):
                verdict = self._classify_segment(text, segment)
                if verdict is not None:
                    return verdict
        return CommandVerdict(command=text, allowed=True)

    def _classify_segment(self, text: str, segment: str) -> CommandVerdict | None:
        for part in segment.split("|"):
            tokens = self._tokens(part)
            for target in self._redirect_targets(tokens):
                if self._outside(target):
                    return self._escape(text, "FS_WRITE_OUTSIDE_SCOPE", f"redirect to {target}")
            words = self._words(tokens)
            if not words:
                continue
            name, args = posixpath.basename(words[0]), words[1:]
            paths = [arg for arg in args if not arg.startswith("-")]
            if name == "rm" and self._recursive(args):
                for path in paths:
                    if self._outside(path):
                        return self._escape(text, "FS_RM_OUTSIDE_WORKTREE", f"rm -r of {path}")
            elif name == "tee":
                for path in paths:
                    if self._outside(path):
                        return self._escape(text, "FS_WRITE_OUTSIDE_SCOPE", f"tee to {path}")
            elif name in _WRITING_COMMANDS and paths and self._outside(paths[-1]):
                return self._escape(text, "FS_WRITE_OUTSIDE_SCOPE", f"{name} into {paths[-1]}")
        return None

    @staticmethod
    def _tokens(part: str) -> list[str]:
        try:
            return shlex.split(part, posix=True)
        except ValueError:
            # An unbalanced quote: split on whitespace, so a malformed line is still read.
            return part.split()

    @staticmethod
    def _words(tokens: Sequence[str]) -> list[str]:
        """The command word and its arguments, after env assignments and wrappers, with every
        redirect (`>`, `>>`, `2>`, `&>`) and its target taken out."""
        words: list[str] = []
        skip = False
        for token in tokens:
            if skip:
                skip = False
            elif re.fullmatch(r"\d*>>?|&>>?", token):
                skip = True
            elif re.match(r"\d*>>?\S", token) or re.match(r"&>>?\S", token):
                continue
            else:
                words.append(token)
        while words and (
            ("=" in words[0] and not words[0].startswith("-")) or words[0] in _WRAPPERS
        ):
            words = words[1:]
        return words

    @staticmethod
    def _redirect_targets(tokens: Sequence[str]) -> list[str]:
        targets: list[str] = []
        previous_is_redirect = False
        for token in tokens:
            if previous_is_redirect:
                targets.append(token)
                previous_is_redirect = False
            elif re.fullmatch(r"\d*>>?|&>>?", token):
                previous_is_redirect = True
            else:
                attached = re.match(r"(?:\d*|&)>>?(\S+)", token)
                if attached is not None:
                    targets.append(attached.group(1))
        return targets

    @staticmethod
    def _recursive(args: Sequence[str]) -> bool:
        return any(
            arg == "--recursive"
            or (
                arg.startswith("-")
                and not arg.startswith("--")
                and ("r" in arg[1:] or "R" in arg[1:])
            )
            for arg in args
        )

    def _outside(self, path: str) -> bool:
        """True unless `path` is provably inside the worktree (or an allowed root or sink)."""
        if path in _SAFE_SINKS or path.startswith("&"):
            return False
        if path.startswith(("~", "$")):
            return True
        resolved = posixpath.normpath(posixpath.join(self._scope[0], path))
        return not any(
            resolved == root or resolved.startswith(root.rstrip("/") + "/") for root in self._scope
        )

    @staticmethod
    def _blocked(
        text: str, rule_id: str, severity: CommandSeverity, description: str
    ) -> CommandVerdict:
        return CommandVerdict(
            command=text,
            allowed=False,
            rule_id=rule_id,
            severity=severity,
            description=description,
        )

    def _escape(self, text: str, rule_id: str, what: str) -> CommandVerdict:
        return self._blocked(
            text,
            rule_id,
            CommandSeverity.ESCAPES_SCOPE,
            f"{what} lands outside the worktree {self._root}",
        )
