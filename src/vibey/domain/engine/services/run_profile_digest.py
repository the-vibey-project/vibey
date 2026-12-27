# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import hashlib
import json
from collections.abc import Mapping

from vibey.domain.engine.services.interfaces.run_profile_digest_interface import (
    RunProfileDigestInterface,
)


class RunProfileDigest(RunProfileDigestInterface):
    """One digest for what a project declares and for what a service's profile declares, so a
    loop service refuses a profile that would give a run anything else (ADR-0139)."""

    def digest(self, isolation: object, engine_environment: object) -> str:
        body = {
            "engine_environment": engine_environment or {},
            "isolation": self._isolation(isolation),
        }
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _isolation(isolation: object) -> object:
        # `worktree` is the default, said or not.
        if isinstance(isolation, Mapping) and isolation.get("level", "worktree") == "worktree":
            return {}
        return isolation or {}
