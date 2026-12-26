# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The benchmark against a real broker and a real cache (#1020); skipped without them."""

from __future__ import annotations

from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache
from vibey.infrastructure.engine.services.redis_cache_adapter import RedisCacheAdapter
from vibey.infrastructure.engine.services.surface_lane_benchmark import SurfaceLaneBenchmark


async def test_a_short_run_against_real_services(amqp_url: str, cache_url: str) -> None:
    amqp = AmqpClient(AmqpSettings(amqp_url))
    pipelined = PipelinedRedisCache(url=cache_url)
    benchmark = SurfaceLaneBenchmark(
        amqp=amqp,
        direct_cache=RedisCacheAdapter(url=cache_url),
        pipelined=pipelined,
        wall_clock=SystemClock(),
    )
    try:
        report = await benchmark.run(operations=200, warmup=10, concurrency=[1, 16])
    finally:
        await pipelined.close()
        await amqp.close()

    modes = report["modes"]
    assert isinstance(modes, dict)
    for cells in modes.values():
        for cell in cells.values():
            assert all(value > 0 for value in cell.values())
