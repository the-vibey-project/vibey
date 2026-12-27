# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.domain.engine.services.interfaces.sovereign_models_interface import (
    SovereignModelsInterface,
)
from vibey.domain.engine.services.sovereign_model import SovereignModel


class SovereignModels(SovereignModelsInterface):
    """Names the sovereign model and resolves what an operator asked for."""

    def __init__(
        self,
        models: tuple[SovereignModel, ...] | None = None,
        default_key: str = SovereignModel.DEFAULT_VARIANT_KEY,
    ) -> None:
        if models is None:
            models = SovereignModel.sovereign_models()
        self._models = models
        self._default_key = default_key

    def all(self) -> tuple[SovereignModel, ...]:
        return self._models

    def default(self) -> SovereignModel:
        return self._by_key(self._default_key)

    def by_key(self, key: str) -> SovereignModel | None:
        wanted = key.strip().lower()
        for model in self._models:
            if model.key == wanted:
                return model
        return None

    def variant_of(self, tag: str) -> SovereignModel | None:
        """The build a tag names exactly, or None for a tag vibey does not know by name."""
        wanted = tag.strip()
        for model in self._models:
            if model.tag == wanted:
                return model
        return None

    def same_family(self, tag: str) -> bool:
        """Whether a tag is one of the builds that share the sovereign architecture."""
        return self.variant_of(tag) is not None

    def resolve(self, name: str) -> str:
        """A variant key becomes its tag; any other name is an Ollama tag and is left alone."""
        found = self.by_key(name)
        return found.tag if found is not None else name

    def from_environment(self, environ: Mapping[str, str], *, explicit: str | None = None) -> str:
        """The tag the local loop runs.

        Precedence: an explicit ``--ollama-model``, then ``VIBEY_OLLAMA_MODEL``, then the variant
        ``VIBEY_SOVEREIGN_MODEL`` names, then the default build. An empty variable counts as
        unset. A name in either of the first two that is a variant key (``stock``) is resolved to
        its tag, so ``--ollama-model stock`` works.
        """
        for raw in (
            explicit,
            environ.get(SovereignModel.OLLAMA_MODEL_ENV),
            environ.get(SovereignModel.SOVEREIGN_MODEL_ENV),
        ):
            if raw is not None and raw.strip():
                return self.resolve(raw.strip())
        return self.default().tag

    def _by_key(self, key: str) -> SovereignModel:
        found = self.by_key(key)
        if found is None:
            raise LookupError(f"no sovereign model is keyed {key!r}")
        return found
