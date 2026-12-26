# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable

from claude_agent_sdk import ClaudeSDKClient

from vibey.application.claudeloop.contracts.turn_outcome import TurnOutcome
from vibey.domain.claudeloop.services.backend_runtime import BackendRuntime
from vibey.domain.claudeloop.services.interfaces.backend_runtime_interface import (
    BackendRuntimeInterface,
)
from vibey.infrastructure.claudeloop.services.gateway import Gateway
from vibey.infrastructure.claudeloop.services.interfaces.claude_capacity_probe_interface import (
    ClaudeCapacityProbeInterface,
)
from vibey.infrastructure.claudeloop.services.options import Options
from vibey.infrastructure.claudeloop.services.turn_accumulator import TurnAccumulator


class ClaudeCapacityProbe(ClaudeCapacityProbeInterface):
    """A one-token, tool-free, transcript-free turn used purely to re-check
    capacity while WAITING. Opens and closes its own throwaway client per
    probe so it never pollutes the main session transcript."""

    def __init__(
        self,
        *,
        cwd: str,
        on_event: Gateway.EventListener | None = None,
        max_buffer_size: int | None = None,
        model: str | None = None,
        backend: BackendRuntimeInterface | None = None,
        client_factory: Callable[..., ClaudeSDKClient] = ClaudeSDKClient,
    ) -> None:
        self._client_factory = client_factory
        self._cwd = cwd
        self._on_event = on_event
        self._max_buffer_size = max_buffer_size
        self._model = model
        # Same backend as the turns — a probe without it would re-check capacity
        # on Anthropic while the run itself talks to a local server.
        self._backend: BackendRuntimeInterface = backend or BackendRuntime()

    def set_model(self, model: str | None) -> None:
        """Keep the probe on the same model as the live run."""
        self._model = model

    async def probe(self) -> TurnOutcome:
        options = Options.build_probe_options(
            cwd=self._cwd,
            max_buffer_size=self._max_buffer_size,
            model=self._model,
            env=self._backend.environment(),
            cli_path=self._backend.cli_path,
        )
        Gateway._logger().info("gateway.probe.start", model=self._model)
        client = self._client_factory(options=options)
        await client.connect()
        try:
            await client.query("Reply with the single word OK and nothing else.")
            accumulator = TurnAccumulator(
                on_event=self._on_event,
                cost_mode=self._backend.cost_mode,
                local_backend=self._backend.local,
            )
            async for message in client.receive_response():
                accumulator.feed(message)
            outcome = accumulator.build()
            Gateway._logger().info("gateway.probe.done", cost_usd=outcome.cost_usd)
            return outcome
        finally:
            await client.disconnect()
