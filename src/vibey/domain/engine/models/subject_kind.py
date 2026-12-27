# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from enum import StrEnum


class SubjectKind(StrEnum):
    """What a measurement is about (8.g)."""

    LOOP = "loop"
    LANE = "lane"
    QUEUE = "queue"
    SURFACE = "surface"
    TEST_RUN = "test_run"
    MODEL = "model"
    CORPUS = "corpus"
