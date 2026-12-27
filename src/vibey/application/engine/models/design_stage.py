# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class DesignStage(StrEnum):
    CONTEXT_FREE = "context_free"
    JOB_STORY = "job_story"
    LADDERING = "laddering"
    EXAMPLE_MAPPING = "example_mapping"
    WALKING_SKELETON = "walking_skeleton"
    NFR_PLANGUAGE = "nfr_planguage"
    PREMORTEM = "premortem"
