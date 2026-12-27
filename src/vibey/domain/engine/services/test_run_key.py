# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
import json
from typing import ClassVar

from vibey.domain.engine.models.test_environment import TestEnvironment
from vibey.domain.engine.models.test_selection import TestSelection
from vibey.domain.engine.services.interfaces.test_run_key_interface import TestRunKeyInterface


class TestRunKey(TestRunKeyInterface):
    """What identifies a test run: the tree, the selection and the environment."""

    __test__: ClassVar[bool] = False
    SCHEMA: ClassVar[str] = "vibey.test.key/1"

    @staticmethod
    def canonical(tree: str, selection: TestSelection, environment: TestEnvironment) -> str:
        body = {
            "schema": TestRunKey.SCHEMA,
            "tree": tree,
            "selection": {
                "command": list(selection.command),
                "argv": list(selection.argv),
                "gates": [[gate.include, gate.fail_under] for gate in selection.gates],
            },
            "environment": {
                "python": environment.python,
                "distributions": environment.distributions,
                "database": environment.database,
                "env": dict(environment.env),
            },
        }
        return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)

    @staticmethod
    def derive(tree: str, selection: TestSelection, environment: TestEnvironment) -> str:
        canonical = TestRunKey.canonical(tree, selection, environment)
        return hashlib.sha256(canonical.encode("ascii")).hexdigest()
