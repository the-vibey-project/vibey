# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Bare `vibey install`: everything this host's default OS needs, from the catalogue (#685).

`--only` narrows it and `--with` extends it. The model pull is large, so it is asked first
unless `--yes`. Nothing is installed on an OS that is not a default one unless it is named.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from typing import Final

import typer

from vibey.application.engine.services.interfaces.local_stack_factory_interface import (
    LocalStackFactoryInterface,
)
from vibey.cli.engine.services.interfaces.install_command_interface import (
    InstallCommandInterface,
)
from vibey.cli.engine.services.interfaces.local_stack_presenter_interface import (
    LocalStackPresenterInterface,
)
from vibey.cli.engine.services.local_stack_presenter import LocalStackPresenter
from vibey.domain.engine.services.dependency_spec import DependencySpec
from vibey.domain.engine.services.interfaces.local_stack_catalogue_interface import (
    LocalStackCatalogueInterface,
)
from vibey.domain.engine.services.interfaces.sovereign_models_interface import (
    SovereignModelsInterface,
)
from vibey.domain.engine.services.local_stack_catalogue import LocalStackCatalogue
from vibey.domain.engine.services.sovereign_model import SovereignModel


class InstallCommand(InstallCommandInterface):
    EXIT_FAILED: Final = 1
    EXIT_USAGE: Final = 2
    _MODEL_KEY: Final = "model"

    def __init__(
        self,
        factory: LocalStackFactoryInterface,
        *,
        catalogue: LocalStackCatalogueInterface | None = None,
        presenter: LocalStackPresenterInterface | None = None,
        confirm: Callable[[str], bool] | None = None,
        models: SovereignModelsInterface = SovereignModel.sovereign_catalog(),
        environ: Mapping[str, str] | None = None,
    ) -> None:
        self._factory = factory
        self._catalogue = catalogue or LocalStackCatalogue()
        self._presenter = presenter or LocalStackPresenter()
        self._confirm = confirm or self._ask
        self._models = models
        self._environ = environ

    @classmethod
    def with_help(cls, catalogue: LocalStackCatalogueInterface | None = None) -> str:
        """`--with`'s help: the opt-in entries and their groups, read from the catalogue."""
        opt_in = [e for e in (catalogue or LocalStackCatalogue()).entries() if not e.default]
        names = sorted({e.key for e in opt_in} | {e.group for e in opt_in})
        return f"Add an opt-in dependency or group: {', '.join(names)}"

    def run(
        self,
        *,
        only: tuple[str, ...] = (),
        extra: tuple[str, ...] = (),
        no_model: bool = False,
        model: str | None = None,
        yes: bool = False,
        check: bool = False,
    ) -> tuple[list[str], int]:
        host = self._factory.host()
        exclude = (self._MODEL_KEY,) if no_model else ()
        try:
            specs = self._catalogue.resolve(host, only=only, extra=extra, exclude=exclude)
            if host is None and not only:
                return [
                    f"{self._factory.host_label()} is not a default OS for `vibey install` "
                    "(Arch Linux, Fedora, macOS); `vibey install --postgres` still installs "
                    "PostgreSQL here"
                ], self.EXIT_FAILED
            if not specs:
                return ["nothing to install"], 0
            environ = os.environ if self._environ is None else self._environ
            tag = model or self._models.from_environment(environ)
            installer = self._factory.build(specs, model=tag)
            if check:
                report = installer.check()
                return self._presenter.lines(report), 0 if report.ok else self.EXIT_FAILED
            blocked = None if host is None else self._factory.precondition()
            if blocked is not None:
                return [blocked], self.EXIT_FAILED
            note: list[str] = []
            if not yes and any(s.key == self._MODEL_KEY for s in specs):
                have = {r.key: r.ok for r in installer.check().reports}
                if not have[self._MODEL_KEY] and not self._confirm(self._question(tag)):
                    specs = self._catalogue.resolve(
                        host, only=only, extra=extra, exclude=(self._MODEL_KEY,)
                    )
                    installer = self._factory.build(specs, model=tag)
                    note = [
                        f"model: not pulling {tag}; pull it later with `vibey install --only model`"
                    ]
        except ValueError as exc:  # UnknownDependency, or a VIBEY_OLLAMA_VARIANT that is not one
            return [str(exc)], self.EXIT_USAGE
        report = installer.install()
        lines = self._presenter.lines(report, self._hints(specs))
        return note + lines, 0 if report.ok else self.EXIT_FAILED

    def _question(self, tag: str) -> str:
        variant = self._models.variant_of(tag)
        size = "download size unknown" if variant is None else f"about {variant.download}"
        return f"Pull the local model {tag} ({size})?"

    def _hints(self, specs: tuple[DependencySpec, ...]) -> dict[str, str]:
        host = self._factory.host()
        return {s.key: r.hint for s in specs if (r := s.recipe(host)) and r.hint}

    @staticmethod
    def _ask(prompt: str) -> bool:
        try:
            return typer.confirm(prompt, default=False)
        except typer.Abort:
            return False
