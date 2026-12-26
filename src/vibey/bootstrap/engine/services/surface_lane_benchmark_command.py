# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Composes the cache-lane benchmark over the real broker and cache clients (#1020)."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TextIO

from vibey.bootstrap.engine.services.interfaces.surface_lane_benchmark_command_interface import (
    SurfaceLaneBenchmarkCommandInterface,
)
from vibey.bootstrap.engine.services.system_clock import SystemClock
from vibey.infrastructure.bootstrap.models.amqp_settings import AmqpSettings
from vibey.infrastructure.bootstrap.services.amqp_client import AmqpClient
from vibey.infrastructure.bootstrap.services.interfaces.amqp_client_interface import (
    AmqpClientInterface,
)
from vibey.infrastructure.engine.services.interfaces.socket_connector_interface import (
    SocketConnectorInterface,
)
from vibey.infrastructure.engine.services.interfaces.stream_connector_interface import (
    StreamConnectorInterface,
)
from vibey.infrastructure.engine.services.pipelined_redis_cache import PipelinedRedisCache
from vibey.infrastructure.engine.services.redis_cache_adapter import RedisCacheAdapter
from vibey.infrastructure.engine.services.surface_lane_benchmark import SurfaceLaneBenchmark


class SurfaceLaneBenchmarkCommand(SurfaceLaneBenchmarkCommandInterface):
    def __init__(
        self,
        *,
        out: TextIO | None = None,
        err: TextIO | None = None,
        amqp_factory: Callable[[AmqpSettings], AmqpClientInterface] = AmqpClient,
        connector: SocketConnectorInterface | None = None,
        stream_connector: StreamConnectorInterface | None = None,
    ) -> None:
        self._out = out or sys.stdout
        self._err = err or sys.stderr
        self._amqp_factory = amqp_factory
        self._connector = connector
        self._stream_connector = stream_connector

    def run(self, argv: Sequence[str]) -> int:
        parser = argparse.ArgumentParser(
            prog="bench_surface_lanes",
            description="Time cache reads directly and through the cache lane.",
        )
        parser.add_argument("--cache-url", required=True)
        parser.add_argument("--amqp-url", required=True)
        parser.add_argument("--operations", type=int, default=10_000)
        parser.add_argument("--warmup", type=int, default=500)
        parser.add_argument(
            "--concurrency",
            type=lambda text: [int(part) for part in text.split(",")],
            default=[1, 16],
        )
        parser.add_argument("--out", type=Path, help="write the JSON here instead of stdout")
        args = parser.parse_args(argv)
        try:
            report = asyncio.run(self._measure(args))
            text = json.dumps(report, indent=2, sort_keys=True) + "\n"
            if args.out is None:
                self._out.write(text)
            else:
                args.out.write_text(text, encoding="utf-8")
        except Exception as error:  # noqa: BLE001 -- reported by type: a URL carries a password
            self._err.write(f"{parser.prog}: {type(error).__name__}; nothing was recorded\n")
            return 1
        return 0

    async def _measure(self, args: argparse.Namespace) -> dict[str, object]:
        amqp = self._amqp_factory(
            AmqpSettings(url=args.amqp_url, connection_name="vibey.surfaces.benchmark")
        )
        pipelined = PipelinedRedisCache(url=args.cache_url, connector=self._stream_connector)
        try:
            await amqp.connect()
            return await SurfaceLaneBenchmark(
                amqp=amqp,
                direct_cache=RedisCacheAdapter(url=args.cache_url, connector=self._connector),
                pipelined=pipelined,
                wall_clock=SystemClock(),
            ).run(operations=args.operations, warmup=args.warmup, concurrency=args.concurrency)
        finally:
            await pipelined.close()
            await amqp.close()
