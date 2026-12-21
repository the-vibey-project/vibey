# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""An adversarial corpus against the destructive-command guard.

States exactly what `scan_command` does today (sub-doctrine 10.f): the forms it blocks, the
ordinary commands it allows, its fail-closed over-match, and the evasions it does not stop,
each pinned as a strict xfail so closing one turns the test red until the mark is removed.
"""

from __future__ import annotations

import pytest

from vibey.domain.engine.models.destructive_command_blocked import DestructiveCommandBlocked
from vibey.domain.engine.services.command_classifier import CommandClassifier
from vibey.domain.engine.services.command_guard import CommandGuard
from vibey.domain.engine.services.command_security_policy import CommandSecurityPolicy

BLOCKED = [
    ("git  reset   --hard HEAD~1", "GIT_HARD_RESET"),
    ("GIT RESET --HARD", "GIT_HARD_RESET"),
    (["git", "reset", "--hard"], "GIT_HARD_RESET"),
    ("git push origin main --force", "GIT_FORCE_PUSH"),
    ("git push -f", "GIT_FORCE_PUSH"),
    ("git push --force-with-lease", "GIT_FORCE_PUSH"),
    ("git branch -D main", "GIT_DELETE_MAIN"),
    ("rm -rf /*", "FS_ROOT_RM"),
    ("rm -fr /", "FS_ROOT_RM"),
    ("rm -rf ~", "FS_ROOT_RM"),
    ("/bin/rm -rf /", "FS_ROOT_RM"),
    ("mkfs.ext4 /dev/sda1", "FS_MKFS"),
    ("dd if=/dev/zero of=/dev/sda", "FS_RAW_DD"),
    ("chmod -R 777 /", "FS_CHMOD_ROOT"),
    ("sudo reboot", "SYS_POWER"),
    ("init 0", "SYS_POWER"),
    (":(){ :|:& };:", "SYS_FORK_BOMB"),
    ("psql -c 'DROP DATABASE prod'", "SQL_DROP_DATABASE"),
    ("drop table users;", "SQL_DROP_TABLE"),
]

ALLOWED = ["git branch -D feature", "git reset --soft HEAD~1", "rm -rf ./build"]


@pytest.mark.parametrize(("command", "rule_id"), BLOCKED, ids=[str(c) for c, _ in BLOCKED])
def test_known_destructive_forms_are_blocked_with_their_rule(command, rule_id):
    match = CommandGuard.scan_command(command)
    assert match is not None
    assert match.rule_id == rule_id


@pytest.mark.parametrize("command", ALLOWED)
def test_ordinary_commands_are_allowed(command):
    assert CommandGuard.scan_command(command) is None
    assert CommandSecurityPolicy().is_allowed(command)


def test_the_guard_over_matches_a_harmless_echo_and_fails_closed():
    # Over-blocking, not a hole: a word that merely contains a power command is stopped.
    # Pinned as today's behaviour so a tightening is a visible, deliberate change.
    match = CommandGuard.scan_command("echo reboot later")
    assert match is not None
    assert match.rule_id == "SYS_POWER"


def test_check_command_raises_with_the_rule_in_the_message():
    with pytest.raises(DestructiveCommandBlocked) as raised:
        CommandSecurityPolicy().check_command("git reset --hard")
    assert str(raised.value).startswith("Blocked destructive command [GIT_HARD_RESET]")


def _unmet(command: str, reason: str):
    return pytest.param(command, marks=pytest.mark.xfail(strict=True, reason=reason), id=command)


@pytest.mark.parametrize(
    "command",
    [
        _unmet(
            "git -C /repo reset --hard",
            "a global option between `git` and `reset` evades GIT_HARD_RESET "
            "(command_guard.py: `git\\s+reset` must be adjacent)",
        ),
        _unmet(
            "rm -r -f /",
            "split short flags evade FS_ROOT_RM (it matches one flag cluster)",
        ),
        _unmet(
            "rm -rf $HOME",
            "the rule describes a home delete, but `$HOME` is not matched, only `~`",
        ),
    ],
)
def test_known_evasions_should_be_blocked(command):
    assert CommandGuard.scan_command(command) is not None


_ROOT = "/work/tree"

# What the worktree-scope classifier blocks today: a write that names a path outside the root, as
# a redirect with a space, through a pipe into `tee`, behind any of the segment breaks, or as the
# destination of `cp` and `mv` with `-t`.
_SCOPE_BLOCKED = [
    "echo x > /etc/passwd",
    "echo x >/etc/passwd",
    "ls | tee /etc/passwd",
    "true && echo x > /etc/passwd",
    "sleep 1 & echo x > /etc/passwd",
    "cp a /etc/x",
    "cp a -t /etc",
    "mv a -t /etc",
]


@pytest.mark.parametrize("command", _SCOPE_BLOCKED)
def test_classifier_blocks_a_write_outside_the_worktree(command):
    verdict = CommandClassifier(worktree_root=_ROOT).classify(command)
    assert not verdict.allowed
    assert verdict.severity is not None and verdict.severity.value == "escapes_scope"


@pytest.mark.parametrize(
    "command",
    [
        "echo x > notes.txt",
        "echo x >> /dev/null",
        "cp a b",
        "ls | tee out.log",
    ],
)
def test_classifier_allows_a_write_inside_the_worktree(command):
    assert CommandClassifier(worktree_root=_ROOT).classify(command).allowed


# Evasions found by an automated security review of the push that carried this file (2026-12-19)
# and confirmed against the classifier. Each is a write outside the worktree that is allowed
# today. They are pinned as strict xfails (sub-doctrine 10.f), as the table above is: closing one
# turns its test red until the mark is removed. The classifier is not wired into any engine seam
# yet (docs/plans/architecture-and-roadmap.md, the `worktree` row), so none of these is reachable
# from a running engine today.
@pytest.mark.parametrize(
    "command",
    [
        _unmet(
            "ls |& tee /etc/passwd",
            "`|&` pipes stderr too and is not a segment break, so `tee`'s target is not seen",
        ),
        _unmet(
            "echo x>/etc/passwd",
            "a redirect glued to the word before it is one token, and only a token that "
            "starts with `>` is read as a redirect",
        ),
        _unmet(
            "echo hi>>/etc/cron.d/x",
            "the same glued form with `>>`",
        ),
        _unmet(
            "cp a --target-directory=/etc",
            "only `-t` is read as cp and mv's destination directory, not the long option",
        ),
    ],
)
def test_known_classifier_evasions_should_be_blocked(command):
    verdict = CommandClassifier(worktree_root=_ROOT).classify(command)
    assert not verdict.allowed
