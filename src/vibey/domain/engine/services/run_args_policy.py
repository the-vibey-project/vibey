# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Whether a run request is safe to run on this loop (ADR-0046, *Security impact*).

The policy is pure: `root` and every path come from the caller, never from a clock or the
filesystem. Whether a path exists is the executor's concern; this module judges only the
request's shape. A request carries no `root` of its own, so the loop's configured root is an
argument.
"""

from __future__ import annotations

import functools
from typing import Final

from vibey.domain.engine.contracts.run_request import RunRequest
from vibey.domain.engine.services.interfaces.run_args_policy_interface import RunArgsPolicyInterface


class RunArgsPolicy(RunArgsPolicyInterface):
    """Whether a RunRequest is safe to run (ADR-0046 *Security impact*): `args[0]` is
    validated by the caller that resolves it to a binary (the executor, never here), but
    every request must still name an absolute `cwd` inside the loop's own root, a `run_dir`
    that cannot leave `cwd`, and at least one non-empty argument."""

    REASON_CWD_NOT_ABSOLUTE: Final = "cwd must be an absolute path"

    REASON_CWD_OUTSIDE_ROOT: Final = "cwd {cwd} is outside the loop root {root}"

    REASON_RUN_DIR_ESCAPES_CWD: Final = "run_dir must not contain '..' or start with '/'"

    REASON_EMPTY_ARGS: Final = "args must not be empty"

    REASON_EMPTY_ARG: Final = "args[{index}] must not be an empty string"

    def reason_to_reject(self, request: RunRequest, *, root: str) -> str | None:
        if not request.cwd.startswith("/"):
            return RunArgsPolicy.REASON_CWD_NOT_ABSOLUTE
        if not self._within(request.cwd, root):
            return RunArgsPolicy.REASON_CWD_OUTSIDE_ROOT.format(cwd=request.cwd, root=root)
        if request.run_dir is not None and not self._safe_relative(request.run_dir):
            return RunArgsPolicy.REASON_RUN_DIR_ESCAPES_CWD
        if not request.args:
            return RunArgsPolicy.REASON_EMPTY_ARGS
        for index, arg in enumerate(request.args):
            if arg == "":
                return RunArgsPolicy.REASON_EMPTY_ARG.format(index=index)
        return None

    @staticmethod
    def _within(cwd: str, root: str) -> bool:
        # A `..` segment would let a string-prefix match walk back out of the root.
        if ".." in cwd.split("/"):
            return False
        if root == "/":
            return True
        normalized_root = root.rstrip("/")
        return cwd == normalized_root or cwd.startswith(normalized_root + "/")

    @staticmethod
    def _safe_relative(run_dir: str) -> bool:
        if run_dir.startswith("/"):
            return False
        parts = run_dir.split("/")
        return ".." not in parts and "" not in parts

    @classmethod
    @functools.cache
    def run_args_policy(cls) -> RunArgsPolicy:
        return RunArgsPolicy()

    """Stateless, so one instance serves. Annotated with the interface so `mypy --strict`
checks the class against its seam."""
