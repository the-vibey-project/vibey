# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import Callable, Mapping

import typer

from vibey.cli.engine.models.family_view import FamilyView
from vibey.cli.engine.models.installed_view import InstalledView
from vibey.cli.engine.models.models_report import ModelsReport
from vibey.cli.engine.services.interfaces.models_command_interface import ModelsCommandInterface
from vibey.cli.engine.services.interfaces.models_presenter_interface import ModelsPresenterInterface
from vibey.domain.engine.services.interfaces.model_families_interface import ModelFamiliesInterface
from vibey.domain.engine.services.model_families import ModelFamilies
from vibey.domain.engine.services.sovereign_model import SovereignModel
from vibey.infrastructure.engine.models.ollama_unavailable import OllamaUnavailable
from vibey.infrastructure.engine.services.interfaces.ollama_models_interface import (
    OllamaModelsInterface,
)
from vibey.infrastructure.engine.services.ollama_models import OllamaModels


class ModelsCommand(ModelsCommandInterface):
    def __init__(
        self,
        *,
        families: ModelFamiliesInterface = ModelFamilies.model_family_catalog(),
        presenter: ModelsPresenterInterface | None = None,
        client_for: Callable[[str], OllamaModelsInterface] = OllamaModels,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        from vibey.cli.engine.services.models_presenter import ModelsPresenter

        self._families = families
        self._presenter = presenter or ModelsPresenter()
        self._client_for = client_for
        self._environ = environ

    def default_tag(self) -> str:
        """`VIBEY_OLLAMA_MODEL`, then `VIBEY_SOVEREIGN_MODEL`'s build, then the sovereign
        default: the one tag `vibey install --model` pulls (ADR-0099)."""
        environ = os.environ if self._environ is None else self._environ
        return SovereignModel.sovereign_catalog().from_environment(environ)

    def run(self, *, as_json: bool) -> None:
        report = self.report()
        if as_json:
            typer.echo(self._presenter.json(report))
        else:
            typer.echo("\n".join(self._presenter.lines(report)))

    def report(self) -> ModelsReport:
        environ = os.environ if self._environ is None else self._environ
        url = environ.get("VIBEY_OLLAMA_URL") or OllamaModels.DEFAULT_OLLAMA_URL
        views = tuple(
            FamilyView(f.key, f.label, f.suggested_tag, f"ollama pull {f.suggested_tag}")
            for f in self._families.all()
        )
        try:
            installed = self._client_for(url).installed()
        except OllamaUnavailable as exc:
            return ModelsReport(views, url, (), str(exc))
        found = []
        for model in installed:
            family = self._families.family_of(model.tag)
            capabilities = None if model.capabilities is None else tuple(sorted(model.capabilities))
            jobs = () if model.capabilities is None else self._families.jobs(model.capabilities)
            found.append(
                InstalledView(
                    model.tag,
                    None if family is None else family.label,
                    round(model.size_bytes / 1e9, 1),
                    capabilities,
                    jobs,
                )
            )
        return ModelsReport(views, url, tuple(found), None)
