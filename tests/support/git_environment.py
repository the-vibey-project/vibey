# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Takes a git hook's variables out of the test process.

Git exports `GIT_DIR`, `GIT_INDEX_FILE` and others to its hooks, and the pre-push hook runs
this suite. They outrank a child's working directory, so a test's `git init`, `config` or
`commit` in `tmp_path` lands in the developer's repository instead.

Not `CleanGitEnvSubprocessExecutor`: it cleans the environment of one command it runs itself.
Tests reach git through their own `subprocess` calls and through shell scripts and hooks, so
the variables have to leave the process every one of those inherits from.
"""

from collections.abc import MutableMapping

from tests.support.interfaces.git_environment_interface import InheritedGitEnvironmentInterface


class InheritedGitEnvironment(InheritedGitEnvironmentInterface):
    """The `GIT_*` variables of one process environment."""

    PREFIX = "GIT_"

    def __init__(self, environment: MutableMapping[str, str]) -> None:
        self._environment = environment

    def remove(self) -> tuple[str, ...]:
        inherited = tuple(sorted(k for k in self._environment if k.startswith(self.PREFIX)))
        for name in inherited:
            del self._environment[name]
        return inherited
