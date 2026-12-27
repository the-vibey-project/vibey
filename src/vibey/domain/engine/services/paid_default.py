# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass

from vibey.domain.engine.models.paid_surface import PaidSurface
from vibey.domain.engine.services.interfaces.paid_default_interface import PaidDefaultInterface


@dataclass(frozen=True, slots=True)
class PaidDefault(PaidDefaultInterface):
    surface: PaidSurface
    product: str
    adapter: str
    role: str

    def explain(self, declared: str) -> str:
        return (
            f"{self.adapter} (declared {declared!r}: {self.product} is {self.role}, "
            "sub-doctrine 8.b)"
        )
