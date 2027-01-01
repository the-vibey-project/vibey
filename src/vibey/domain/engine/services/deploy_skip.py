# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Taking back a project's `[deploy] skip` (pure)."""

from collections.abc import Mapping

from vibey.domain.engine.services.interfaces.deploy_skip_interface import DeploySkipInterface


class DeploySkip(DeploySkipInterface):
    @staticmethod
    def without(config: Mapping[str, object]) -> dict[str, object]:
        kept = dict(config)
        table = kept.get("deploy")
        if isinstance(table, Mapping) and "skip" in table:
            rest = {key: value for key, value in table.items() if key != "skip"}
            if rest:
                kept["deploy"] = rest
            else:
                del kept["deploy"]
        return kept
