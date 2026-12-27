# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class DeploymentRoute(StrEnum):
    STAY_IN_EXECUTE = "stay_in_execute"
    ENTER_REVIEW = "enter_review"
    ROUTE_TO_DESIGN = "route_to_design"
    ROUTE_TO_DEPLOY_DESIGN = "route_to_deploy_design"
