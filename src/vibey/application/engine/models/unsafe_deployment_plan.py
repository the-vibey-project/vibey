# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from vibey.domain.engine.models.deployment_failure_class import DeploymentFailureClass


class UnsafeDeploymentPlan(Exception):
    """A plan DEPLOY_EXECUTE must not apply (ADR-0013): it names why, for triage."""

    def __init__(self, message: str, *, failure_class: DeploymentFailureClass) -> None:
        super().__init__(message)
        self.failure_class = failure_class
