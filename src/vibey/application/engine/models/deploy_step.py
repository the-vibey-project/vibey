# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Phase ⑤ DEPLOY EXECUTE durable execution graph handler (Milestone 10 task 10.6)."""

from enum import StrEnum


class DeployStep(StrEnum):
    DISCOVER = "discover"
    PLAN = "plan"
    VALIDATE = "validate"
    APPLY = "apply"
    CONFIGURE = "configure"
    MIGRATE = "migrate"
    RELEASE = "release"
    VERIFY = "verify"
