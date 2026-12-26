# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from dataclasses import dataclass, field

from vibey.domain.engine.models.surface_cache_lane_config import SurfaceCacheLaneConfig
from vibey.domain.engine.services.config import Config


@dataclass(frozen=True, slots=True)
class SurfacesConfig:
    """`[surfaces]`: settings every sovereign surface adapter and lane shares.

    The number of lanes per surface and the write prefetch are deliberately not keys:
    both are 1, because replaying a surface's writes safely depends on their order.
    """

    transport: str = Config.DEFAULT_SURFACE_TRANSPORT
    adapter_timeout_seconds: int = Config.DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS
    read_timeout_seconds: int = 5
    write_timeout_seconds: int = 30
    operation_timeout_seconds: int = 60
    send_start_by_seconds: int = 86_400
    sends_await_outcome: bool = False
    delivery_limit: int = 5
    consumer_timeout_seconds: int = 900
    retry_backoff_seconds: tuple[int, ...] = (1, 5, 30)
    read_prefetch: int = 64
    read_max_length: int = 10_000
    write_max_length: int = 100_000
    inline_max_bytes: int = 8_388_608
    reconcile_interval_seconds: int = 30
    dead_drain_batch: int = 100
    standby_poll_seconds: int = 5
    lane_retune_seconds: int = 60
    drain_grace_seconds: int = 30
    cache: SurfaceCacheLaneConfig = field(default_factory=SurfaceCacheLaneConfig)
