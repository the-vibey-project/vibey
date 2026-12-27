# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`build_app`'s production resources over an in-memory ORM seam: no database is reached."""

from tests.fakes.orm import FakeOrm, FakeResult
from vibey.bootstrap.engine.services.postgres_resources_factory import PostgresResourcesFactory


class FakeSeamResources:
    """The factory a wiring test hands `build_app`, its server above the support floor."""

    @staticmethod
    def factory() -> PostgresResourcesFactory:
        return PostgresResourcesFactory(
            database_url=lambda: "postgresql://x",
            orm=FakeOrm(FakeResult(scalar="170000")),
        )
