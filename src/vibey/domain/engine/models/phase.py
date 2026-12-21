# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class Phase(StrEnum):
    INTAKE = "intake"
    DESIGN = "design"
    VISUAL_DESIGN = "visual_design"  # optional, unnumbered interstitial
    BUILD = "build"
    REVIEW = "review"
    DEPLOY_DESIGN = "deploy_design"  # Phase ④
    DEPLOY_EXECUTE = "deploy_execute"  # Phase ⑤
    DEPLOY_REVIEW = "deploy_review"  # Phase ⑥
    DEPLOY = "deploy"  # legacy single-phase bridge
    DONE = "done"
    ABANDONED = "abandoned"
