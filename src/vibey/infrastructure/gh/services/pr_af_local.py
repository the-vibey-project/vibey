# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.pr_af_local_interface import PrAfLocalInterface


class PrAfLocal(PrAfLocalInterface):
    """Point Agent-Field `pr-af` at a model the operator serves, instead of OpenRouter.

    pr-af has one model setting (`PR_AF_MODEL`) used by every one of its agents, and a container
    entrypoint that writes an opencode configuration naming only OpenRouter. Reaching a local
    server therefore takes three things, all of them configuration: the opencode harness in
    place of the default one, an opencode provider for the server's OpenAI-compatible endpoint,
    and an entrypoint that writes that provider instead of the OpenRouter one.

    This module renders exactly that as a `docker-compose.override.yml`, which compose loads
    beside the pinned checkout's own file. Third-party code is never patched -- it stays the
    bytes at the pinned SHA -- and the override is a reviewed, tested artefact of this
    repository. It also blanks `OPENROUTER_API_KEY` inside the container: a review declared
    local must not be able to reach the paid router even by accident.

    The server is the sovereign lane's by default (`[pr_automation.fallback]`), so one
    declaration of "which local model, where" serves both lanes.
    """

    OVERRIDE_NAME = "docker-compose.override.yml"

    _HOST_ALIAS = "host.docker.internal"

    _LOOPBACK = frozenset({"127.0.0.1", "localhost", "0.0.0.0", "::1"})  # nosec B104 - a loopback allow-list, not a bind

    _PROVIDER_ID = "ollama"

    _LITELLM_PREFIX = "ollama_chat"

    _ENTRYPOINT = (
        'dir="${XDG_CONFIG_HOME:-$HOME/.config}/opencode"; '
        'mkdir -p "$dir"; '
        'printf \'%s\' "$OPENCODE_CONFIG_JSON" > "$dir/opencode.json"; '
        'exec "$@"'
    )

    @staticmethod
    def _escape(text: str) -> str:
        """Compose reads `$name` as interpolation, so every literal dollar is doubled."""
        return text.replace("$", "$$")

    @staticmethod
    def _scalar(text: str) -> str:
        """A YAML double-quoted scalar. JSON strings are valid YAML, and are escaped for compose."""
        return json.dumps(PrAfLocal._escape(text))

    @staticmethod
    def main(argv: Sequence[str] | None = None) -> int:
        from vibey.infrastructure.gh.services.pr_af_local_command import PrAfLocalCommand

        parser = argparse.ArgumentParser(
            prog="python -m vibey.infrastructure.gh.services.pr_af_local"
        )
        parser.add_argument("--directory", required=True, type=Path, help="the pr-af checkout")
        args = parser.parse_args(argv)
        return PrAfLocalCommand(
            InfrastructureGhConfig.load_config(), directory=args.directory
        ).run()
