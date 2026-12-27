# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.private_detail_class import PrivateDetailClass


@dataclass(frozen=True, slots=True)
class PrivateDetailMatch:
    detail_class: PrivateDetailClass
    start: int
    end: int
