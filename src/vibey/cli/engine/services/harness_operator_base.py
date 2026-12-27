# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""What the harness's operator commands share: opening a composition and refusing (issue #734).

Declared by `interfaces/harness_operator_base_interface.py`."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

import typer

from vibey.bootstrap.engine.services.harness_composition import HarnessComposition
from vibey.bootstrap.engine.services.interfaces.harness_composition_interface import (
    HarnessCompositionInterface,
)
from vibey.cli.engine.services.errors import Errors
from vibey.cli.engine.services.harness_run_command import HarnessRunCommand
from vibey.cli.engine.services.interfaces.harness_operator_base_interface import (
    HarnessOperatorBaseInterface,
)
from vibey.domain.engine.models.vibey_config import VibeyConfig
from vibey.infrastructure.engine.services.config_loader import ConfigLoader


class HarnessOperatorBase(HarnessOperatorBaseInterface):
    """Every collaborator is a seam."""

    test_app = HarnessRunCommand.test_app

    def __init__(
        self,
        *,
        composition_factory: Callable[..., HarnessCompositionInterface] = (
            HarnessComposition.from_sources
        ),
        config_loader: Callable[
            [Path, Mapping[str, str]], VibeyConfig
        ] = ConfigLoader.load_config_from_path,
        default_config: Path = Path("vibey.toml"),
        echo: Callable[..., object] = typer.echo,
    ) -> None:
        self._factory = composition_factory
        self._load = config_loader
        self._default_config = default_config
        self._echo = echo

    def open(self, config: Path | None, environ: Mapping[str, str]) -> HarnessCompositionInterface:
        path = config or (self._default_config if self._default_config.exists() else None)
        loaded = None if path is None else self._load(path, environ)
        return self._factory(loaded, environ, config_path=path)

    def refuse(self, verb: str, reason: object) -> int:
        self._echo(f"vibey test {verb}: {reason}", err=True)
        return Errors.EXIT_USAGE
