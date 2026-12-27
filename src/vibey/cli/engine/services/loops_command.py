# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import os
from collections.abc import Sequence
from pathlib import Path

import typer

from vibey.application.engine.contracts.engine_context import EngineContext
from vibey.application.engine.contracts.loops_report import LoopsReport
from vibey.application.engine.services.interfaces.loop_catalog_interface import LoopCatalogInterface
from vibey.application.engine.services.loop_catalog import LoopCatalog
from vibey.cli.engine.services.interfaces.loops_command_interface import LoopsCommandInterface
from vibey.cli.engine.services.interfaces.loops_presenter_interface import LoopsPresenterInterface
from vibey.domain.engine.models.config_error import ConfigError
from vibey.domain.engine.models.engine_id import EngineId
from vibey.domain.engine.services.engine_descriptor import EngineDescriptor
from vibey.infrastructure.engine.services.claudeloop_local_descriptors import (
    ClaudeloopLocalDescriptors,
)
from vibey.infrastructure.engine.services.interfaces.local_endpoint_environment_interface import (
    LocalEndpointEnvironmentInterface,
)
from vibey.infrastructure.engine.services.interfaces.local_engine_settings_interface import (
    LocalEngineSettingsInterface,
)
from vibey.infrastructure.engine.services.interfaces.run_argv_template_interface import (
    RunArgvTemplateInterface,
)
from vibey.infrastructure.engine.services.local_endpoint_environment import LocalEndpointEnvironment
from vibey.infrastructure.engine.services.local_engine_settings import LocalEngineSettings
from vibey.infrastructure.engine.services.run_argv_template import RunArgvTemplate


class LoopsCommand(LoopsCommandInterface):
    """Reads each engine as vibey's own resolvers see it right now, asks the one catalog to
    assemble the loops, prints.

    The resolvers are the ones `vibey doctor` reads: `settings` for the local switches and
    the claudeloop-local profile, `endpoint` for the model vibey hands a local engine. Left
    out, they are built when the command runs, from this process's environment and
    `./vibey.toml`.
    """

    def __init__(
        self,
        *,
        catalog: LoopCatalogInterface = LoopCatalog.loop_catalog(),
        presenter: LoopsPresenterInterface | None = None,
        templates: RunArgvTemplateInterface = RunArgvTemplate.run_argv_template(),
        descriptors: Sequence[EngineDescriptor] = ClaudeloopLocalDescriptors.all_descriptors(),
        settings: LocalEngineSettingsInterface | None = None,
        endpoint: LocalEndpointEnvironmentInterface | None = None,
    ) -> None:
        from vibey.cli.engine.services.loops import Loops

        if presenter is None:
            presenter = Loops.loops_presenter()
        self._catalog = catalog
        self._presenter = presenter
        self._templates = templates
        self._descriptors = descriptors
        self._settings = settings
        self._endpoint = endpoint

    def run(self, *, as_json: bool) -> None:
        report = self.report()
        if as_json:
            typer.echo(self._presenter.json(report))
        else:
            typer.echo("\n".join(self._presenter.lines(report)))

    def report(self) -> LoopsReport:
        """The loops as the catalog assembles them from this process's resolvers."""
        from vibey.cli.engine.services.loops import Loops

        try:
            contexts = self._contexts()
        except ConfigError as exc:
            # Named, never shown: the setting's value can carry a credential, and this
            # message reaches a terminal. `from None` keeps the original out of a traceback.
            raise ConfigError(exc.path, Loops.MALFORMED_SETTING) from None
        return self._catalog.report(contexts)

    def _contexts(self) -> list[EngineContext]:
        """Every engine as `vibey doctor` would resolve it here: a local engine through its
        switch and the configured claudeloop-local profile, every other one as declared."""
        settings: LocalEngineSettingsInterface = (
            self._settings
            if self._settings is not None
            else LocalEngineSettings.from_toml(Path.cwd() / "vibey.toml", environ=os.environ)
        )
        endpoint: LocalEndpointEnvironmentInterface = (
            self._endpoint if self._endpoint is not None else LocalEndpointEnvironment(os.environ)
        )
        contexts: list[EngineContext] = []
        for declared in self._descriptors:
            switch = settings.switch_for(declared.engine_id)
            # claudeloop-local has no switch, yet it is profile-built and declared-only
            # (ADR-0137), so it is resolved here as a switched engine is.
            optional = switch is not None or declared.engine_id is EngineId.CLAUDELOOP_LOCAL
            descriptor = settings.descriptor(declared.engine_id) if optional else declared
            contexts.append(
                EngineContext(
                    descriptor=descriptor,
                    # Any other engine is listed as on: the selector may pick it
                    # whenever it is eligible. Listing it does not select it.
                    enabled=not optional or settings.enabled(declared.engine_id),
                    run=self._templates.template(descriptor),
                    switch=switch,
                    model=endpoint.model_for(declared.engine_id),
                    on_by_default=settings.on_by_default(declared.engine_id),
                )
            )
        return contexts
