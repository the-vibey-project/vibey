# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The default factory's engine against a real PostgreSQL."""

from sqlalchemy import select

from vibey.infrastructure.bootstrap.services.async_engine_factory import AsyncEngineFactory


async def test_the_default_engine_talks_to_postgres(database_url: str) -> None:
    engine = AsyncEngineFactory().create(database_url)
    try:
        async with engine.connect() as conn:
            assert (await conn.execute(select(1))).scalar() == 1
    finally:
        await engine.dispose()
