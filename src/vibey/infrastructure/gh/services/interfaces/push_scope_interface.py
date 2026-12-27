# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.push_verdict import PushVerdict


@runtime_checkable
class PushScopeInterface(Protocol):
    """Judges the refs git hands a pre-push hook, by the gate's own rule.

    A push carries no code only when every ref it updates is the declared heartbeat ref and
    every commit it sends is the empty tree with no parents, bringing no other object with
    it. Objects are read as the push sends them -- replacement refs ignored, the whole
    object set walked -- and every other push, including every push whose objects cannot be
    read, carries code and the full gate judges it.
    """

    def judge(self, pre_push_input: str) -> PushVerdict:
        """The verdict on git's pre-push standard input: one line per ref,
        `<local ref> <local object> <remote ref> <remote object>`."""
        ...

    def is_empty_root(self, commit: str) -> tuple[bool, str]:
        """Whether `commit` is a commit whose tree is empty, which has no parents, and which
        brings no other object with it; when it is not, the reason names what it carries."""
        ...
