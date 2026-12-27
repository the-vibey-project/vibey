# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from collections.abc import Mapping

from vibey.domain.engine.models.engine_id import EngineId
from vibey.infrastructure.engine.services.interfaces.local_endpoint_environment_interface import (
    LocalEndpointEnvironmentInterface,
)
from vibey.infrastructure.engine.services.local_engines import LocalEngines
from vibey.infrastructure.engine.services.ollama_chat import OllamaChat
from vibey.infrastructure.engine.services.ollama_chat_client import OllamaChatClient


class LocalEndpointEnvironment(LocalEndpointEnvironmentInterface):
    """`VIBEY_OLLAMA_URL`, the one operator setting, in each local engine's own terms.

    Declared by `interfaces/local_engines_interface.py`. The DESIGN and DECOMPOSE
    providers already read `VIBEY_OLLAMA_URL` / `VIBEY_OLLAMA_MODEL` through
    `OllamaChatClient`; this reads the same two through the same client -- so the URL is
    validated by the same rule and defaults the same way -- and hands each local runner
    its own names for them (ADR-0064):

    - gptossloop: `GPTOSSLOOP_BASE_URL` = `<VIBEY_OLLAMA_URL>/v1`, and `GPTOSSLOOP_MODEL`
      = `--ollama-model`, else `VIBEY_OLLAMA_MODEL`, else the default -- the providers'
      model, so BUILD and DESIGN run the same one;
    - qwenloop: `QWENLOOP_BASE_URL` only. It runs the Qwen model it names itself, and
      this era's default model is not one.

    Each is derived only when `VIBEY_OLLAMA_URL` is set and the target is not already
    set: an operator who configured a runner directly keeps what they configured, and
    one who configured nothing keeps the runner's own backend selection.
    claudeloop-local gets nothing here -- its endpoint is its claudeloop profile's
    `base_url`.
    """

    def __init__(self, environ: Mapping[str, str], *, model: str | None = None) -> None:
        self._environ = environ
        self._model = model

    def model_for(self, engine_id: EngineId) -> str | None:
        """The model `engine_id` runs, when it reaches the engine by a path vibey knows.

        For a local runner, exactly as the model reaches it: its own model variable
        (`GPTOSSLOOP_MODEL`, `QWENLOOP_MODEL`) as the operator set it (the runner reads it
        and ignores a blank one, and the overlay never replaces it); else the model
        `overlay_for` hands it, which it does only for gptossloop and only when
        `VIBEY_OLLAMA_URL` is set; else None, and the runner's own configuration chooses.
        None for every other engine: a model named in its argv, or chosen by its own
        configuration, is not one vibey hands it.

        The overlay is resolved first, always: a malformed endpoint setting is refused here
        exactly as the worker refuses it, even when the model variable would name the model.
        """
        variables = LocalEngines.RUNNER_VARIABLES.get(engine_id)
        if variables is None:
            return None
        handed = self.overlay_for(engine_id)
        named = (self._environ.get(variables.model) or "").strip()
        return named or handed.get(variables.model)

    def overlay_for(self, engine_id: EngineId) -> dict[str, str]:
        variables = LocalEngines.RUNNER_VARIABLES.get(engine_id)
        if variables is None or not self._environ.get(OllamaChat.OLLAMA_URL_ENV):
            return {}
        client = OllamaChatClient.from_environment(self._environ, model=self._model)
        derived = {variables.base_url: f"{client.base_url}/v1"}
        if engine_id in LocalEngines.HANDED_A_MODEL:
            derived[variables.model] = client.model
        return {key: value for key, value in derived.items() if not self._environ.get(key)}
