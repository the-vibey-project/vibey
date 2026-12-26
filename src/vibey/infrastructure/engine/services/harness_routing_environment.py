# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from vibey.domain.engine.models.test_route_mode import TestRouteMode
from vibey.infrastructure.engine.services.interfaces.harness_routing_environment_interface import (
    HarnessRoutingEnvironmentInterface,
)
from vibey.infrastructure.engine.services.interfaces.test_harness_settings_interface import (
    TestHarnessSettingsInterface,
)


class HarnessRoutingEnvironment(HarnessRoutingEnvironmentInterface):
    """What an engine's environment carries so that a model's `pytest` is routed through the
    test harness (8.e, ADR-0045 section 10). The wait is below the engine's shell limit, so a
    model reads "still running" and retries instead of having its command killed."""

    def __init__(self, settings: TestHarnessSettingsInterface) -> None:
        self._settings = settings

    def overlay(self) -> dict[str, str]:
        if self._settings.route_engines == TestRouteMode.OFF:
            return {}
        return {
            "VIBEY_HARNESS_ROUTE": str(self._settings.route_engines),
            "VIBEY_HARNESS_WAIT_SECONDS": str(self._settings.engine_wait_seconds),
        }
