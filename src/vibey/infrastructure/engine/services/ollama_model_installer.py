# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The local model as one dependency of the local stack (#681).

No pull client of its own (10.e): `OllamaModels` answers what is there, `OllamaModelPuller`
pulls. This only speaks the stack's `DependencyInstaller` port over the two.
"""

from __future__ import annotations

from collections.abc import Callable

from vibey.domain.engine.models.dependency_report import DependencyReport
from vibey.domain.engine.models.dependency_state import DependencyState
from vibey.infrastructure.engine.models.ollama_pull import OllamaPull
from vibey.infrastructure.engine.models.ollama_unavailable import OllamaUnavailable
from vibey.infrastructure.engine.services.interfaces.ollama_model_installer_interface import (
    OllamaModelInstallerInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_model_puller_interface import (
    OllamaModelPullerInterface,
)
from vibey.infrastructure.engine.services.interfaces.ollama_models_interface import (
    OllamaModelsInterface,
)


class OllamaModelInstaller(OllamaModelInstallerInterface):
    def __init__(
        self,
        key: str,
        model: str,
        models: OllamaModelsInterface,
        puller: OllamaModelPullerInterface,
        *,
        say: Callable[[str], None],
    ) -> None:
        self.key = key
        self._model = model
        self._models = models
        self._puller = puller
        self._say = say

    def check(self) -> DependencyReport:
        try:
            names = {model.tag for model in self._models.installed()}
        except OllamaUnavailable as exc:
            return self._not_ready(DependencyState.STOPPED, str(exc))
        wanted = {self._model}
        if OllamaPull._LATEST not in self._model:
            wanted.add(f"{self._model}{OllamaPull._LATEST}")
        if wanted & names:
            return DependencyReport(self.key, DependencyState.READY, f"{self._model} is pulled")
        return self._not_ready(DependencyState.MISSING, f"{self._model} is not pulled")

    def install(self) -> DependencyReport:
        result = self._puller.install(self._model, self._say, None)
        if not result.ok:
            return self._not_ready(DependencyState.FAILED, result.detail)
        return DependencyReport(
            self.key, DependencyState.READY, result.detail, changed=result.changed
        )

    def _not_ready(self, state: DependencyState, detail: str) -> DependencyReport:
        return DependencyReport(self.key, state, detail, fix=f"vibey install --only {self.key}")
