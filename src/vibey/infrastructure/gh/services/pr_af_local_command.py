# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TextIO

from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.pr_af_local_command_interface import (
    PrAfLocalCommandInterface,
)
from vibey.infrastructure.gh.services.interfaces.pr_af_local_model_interface import (
    PrAfLocalModelInterface,
)


class PrAfLocalCommand(PrAfLocalCommandInterface):
    """The workflow step: write the override beside the pinned checkout, say which model."""

    def __init__(
        self,
        cfg: GhConfig | None = None,
        *,
        directory: Path,
        env: Mapping[str, str] | None = None,
        out: TextIO = sys.stdout,
    ) -> None:
        self._cfg = cfg or InfrastructureGhConfig.load_config()
        self._directory = directory
        self._env = env if env is not None else os.environ
        self._out = out

    def run(self) -> int:
        from vibey.infrastructure.gh.services.pr_af_local_model import PrAfLocalModel

        pr_af = self._cfg.pr_automation.pr_af
        if not (pr_af.enabled and pr_af.host_provider == "local"):
            print(
                'pr-af: the host venue is not declared local (host_provider = "local")',
                file=sys.stderr,
            )
            return 2
        if not self._directory.is_dir():
            print(f"pr-af: no checkout at {self._directory}", file=sys.stderr)
            return 2
        local = PrAfLocalModel(self._cfg)
        path = local.write_override(self._directory)
        print(
            json.dumps(
                {"model": local.model, "server": local.container_base_url, "path": str(path)}
            ),
            file=self._out,
        )
        self._summarise(local)
        return 0

    def _summarise(self, local: PrAfLocalModelInterface) -> None:
        target = self._env.get("GITHUB_STEP_SUMMARY")
        if not target:
            return
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(
                "### pr-af local model\n\n"
                f"- Model: `{local.model}` (no OpenRouter key is passed to the container)\n"
                f"- Server, from the container: `{local.container_base_url}`\n"
            )
