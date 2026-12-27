# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import posixpath
import re
import shlex
from collections.abc import Sequence

from vibey.domain.engine.models.command_severity import CommandSeverity
from vibey.domain.engine.services.command_guard import CommandGuard
from vibey.domain.engine.services.command_verdict import CommandVerdict
from vibey.domain.engine.services.interfaces.command_classifier_interface import (
    CommandClassifierInterface,
)


class CommandClassifier(CommandClassifierInterface):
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
        legacy = CommandGuard.scan_command(text)
        if legacy is not None:
            return self._blocked(
                text, legacy.rule_id, CommandSeverity.DESTRUCTIVE, legacy.description
            )
        if CommandGuard._PIPE_TO_SHELL.search(text):
            return self._blocked(
                text,
                "NET_PIPE_TO_SHELL",
                CommandSeverity.UNTRUSTED_CODE,
                "Downloaded code piped straight into a shell",
            )
        if self._scope:
            for segment in CommandGuard._SEGMENT_BREAK.split(text):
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
            elif name in CommandGuard._WRITING_COMMANDS and paths and self._outside(paths[-1]):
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
            ("=" in words[0] and not words[0].startswith("-")) or words[0] in CommandGuard._WRAPPERS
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
        if path in CommandGuard._SAFE_SINKS or path.startswith("&"):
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
