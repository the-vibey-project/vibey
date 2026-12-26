# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path

from vibey.cli.engine.services.interfaces.forecast_billing_location_interface import (
    ForecastBillingLocationInterface,
)
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig


class ForecastBillingLocation(ForecastBillingLocationInterface):
    """Where `vibey-gh forecast` reads a repository's billing ledger.

    The `[estimate.forecast] billing_ledger` key of that repository's `.vibey-gh.toml`,
    resolved against the vibey-gh root that holds `repo_path`, which is the resolution
    the forecast applies. One key, read by both sides (12.c, 10.e).
    """

    def resolve(self, repo_path: Path) -> Path:
        config = InfrastructureGhConfig.load_config(repo_path)
        configured = Path(config.estimate.forecast_billing_ledger)
        return configured if configured.is_absolute() else config.root / configured
