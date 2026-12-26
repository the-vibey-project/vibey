# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.memory_sampler_interface import (
    MemorySamplerInterface,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from vibey.infrastructure.runners.services.interfaces.memory_probe_interface import (
        MemoryProbeInterface,
    )
from vibey.infrastructure.gh.models.machine import Machine
from vibey.infrastructure.gh.services.interfaces.darwin_memory_sampler_interface import (
    DarwinMemorySamplerInterface,
)


class DarwinMemorySampler(DarwinMemorySamplerInterface, MemorySamplerInterface):
    """The hardware side on macOS, read from `sysctl` and `vm_stat`.

    Unreadable fields report zero rather than a guess -- a projection built on invented
    numbers is worse than no projection -- and a machine that would not state its own
    size reports `readable=False` so the caller can fail loudly instead.
    """

    def __init__(
        self,
        probe: MemoryProbeInterface | None = None,
        *,
        run: Callable[..., str] | None = None,
    ) -> None:
        self._probe = probe
        self._run = run

    def _physical_total(self) -> int:
        """Bytes of physical memory, read by the family probe (#383, sub-doctrine 10.e)."""
        from vibey.infrastructure.gh.services.fit_support import FitSupport

        probe = self._probe
        if probe is None:
            # Imported here, not at the top: `import vibey.cli.gh.services.cli` must keep working with only
            # this package on PYTHONPATH -- the self-hosted pre-push hook runs exactly that
            # (vibey_gh/templates/githooks/pre-push, `vibey_gh_self`).
            from vibey.infrastructure.runners.services.memory_probe import MemoryProbe

            run = self._run or FitSupport._run
            probe = MemoryProbe(platform_name="darwin", runner=lambda argv: run(*argv))
        return probe.total_bytes() or 0

    def sample(self) -> Machine:
        from vibey.infrastructure.gh.services.fit_support import FitSupport

        total_bytes = self._physical_total()
        run = self._run or FitSupport._run

        free_gb = 0.0
        stat = run("vm_stat")
        if stat:
            page_size = 4096
            first = stat.splitlines()[0] if stat.splitlines() else ""
            for token in first.replace(")", " ").split():
                if token.isdigit():
                    page_size = int(token)
                    break
            pages: dict[str, int] = {}
            for line in stat.splitlines():
                key, _, value = line.partition(":")
                digits = value.strip().rstrip(".")
                if key.strip() in FitSupport._PAGE_KEYS and digits.isdigit():
                    pages[key.strip()] = int(digits)
            free_pages = pages.get("Pages free", 0) + pages.get("Pages inactive", 0)
            free_gb = round(free_pages * page_size / 1e9, 2)

        swap_used = swap_total = 0.0
        swap = run("sysctl", "-n", "vm.swapusage")
        for token in swap.replace("=", " ").split():
            if token.endswith("M") and token[:-1].replace(".", "", 1).isdigit():
                gb = float(token[:-1]) / 1024
                if swap_total == 0.0:
                    swap_total = round(gb, 2)
                elif swap_used == 0.0:
                    swap_used = round(gb, 2)
        return Machine(
            total_gb=round(total_bytes / 1e9, 2),
            free_gb=free_gb,
            swap_used_gb=swap_used,
            swap_total_gb=swap_total,
            readable=total_bytes > 0,
        )
