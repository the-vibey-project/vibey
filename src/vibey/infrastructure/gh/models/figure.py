# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.services.interfaces.paper_figure_interface import PaperFigureInterface


@dataclass(frozen=True)
class Figure(PaperFigureInterface):
    """One figure of the paper, read out of its ```latex fence."""

    label: str
    environment: str
    caption: str
    picture: str
    fence: str
