# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Phase ⑥ DEPLOY REVIEW loop routing handler (Milestone 10 task 10.11)."""

from enum import StrEnum


class DeployReviewAction(StrEnum):
    APPROVE = "approve"
    LOOP_DESIGN = "loop_deploy_design"
    RETRY_EXECUTE = "retry_deploy_execute"
    LOOP_CODE_FIX = "loop_code_fix"
    ABORT = "abort"
