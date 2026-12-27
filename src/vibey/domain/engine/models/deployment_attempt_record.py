# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass


@dataclass(slots=True, frozen=True)
class DeploymentAttemptRecord:
    attempt_number: int
    elapsed_seconds: float
    total_spent_usd: float
    last_failure_class: DeploymentFailureClass | None = None
