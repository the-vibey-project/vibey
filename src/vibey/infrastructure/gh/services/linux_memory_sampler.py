# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from typing import TYPE_CHECKING

from vibey.infrastructure.gh.services.interfaces.memory_sampler_interface import (
    MemorySamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.text_file_reader_interface import (
    TextFileReaderInterface,
)

if TYPE_CHECKING:
    from vibey.infrastructure.runners.services.interfaces.memory_probe_interface import (
        MemoryProbeInterface,
    )
from vibey.infrastructure.gh.models.machine import Machine
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.interfaces.linux_memory_sampler_interface import (
    LinuxMemorySamplerInterface,
)
from vibey.infrastructure.gh.services.text_file_reader import TextFileReader


class LinuxMemorySampler(LinuxMemorySamplerInterface, MemorySamplerInterface):
    """The hardware side on Linux, read from the kernel's own files.

    `/proc/meminfo` describes the machine; inside a container it describes the *host*,
    which is the wrong machine -- the process is killed at the cgroup limit long before
    it reaches the host's total. So a cgroup limit, when one exists, wins over
    `/proc/meminfo`: v2 (`memory.max`) first, then v1 (`memory.limit_in_bytes`). A value
    of `max`, or a limit at or above what the host itself has, is not a limit at all --
    that is how both cgroup versions spell "unlimited" -- and the host's own numbers
    stand.

    When neither answers, every field is zero and `readable` is false: doctrine 10's
    floor, stated loudly, rather than a machine that silently appears to have no memory.

    Every path is injected and every read goes through `TextFileReaderInterface`, so a
    test on any platform hands this sampler exact file contents instead of patching
    module attributes (sub-doctrine 9.b).
    """

    def __init__(
        self,
        reader: TextFileReaderInterface | None = None,
        *,
        meminfo_path: str = FitSupport.LINUX_MEMINFO_PATH,
        cgroup_limit_paths: tuple[str, ...] = FitSupport.LINUX_CGROUP_MEMORY_LIMIT_PATHS,
        cgroup_usage_paths: tuple[str, ...] = FitSupport.LINUX_CGROUP_MEMORY_USAGE_PATHS,
        cgroup_swap_limit_paths: tuple[str, ...] = FitSupport.LINUX_CGROUP_SWAP_LIMIT_PATHS,
        cgroup_swap_usage_paths: tuple[str, ...] = FitSupport.LINUX_CGROUP_SWAP_USAGE_PATHS,
        proc_self_cgroup_path: str = FitSupport.LINUX_PROC_SELF_CGROUP,
        probe: MemoryProbeInterface | None = None,
    ) -> None:
        self._reader: TextFileReaderInterface = TextFileReader() if reader is None else reader
        self._meminfo_path = meminfo_path
        self._probe = probe
        # Each tuple gains this process's OWN cgroup ahead of the hierarchy root, so a
        # container that is not at the root is read where its limit actually is. Ahead,
        # not instead: `_first_int` walks the tuple in order, so a derived path that does
        # not exist or holds `max` falls through to the root exactly as before. The
        # addition can therefore only replace a missing answer with a real one -- never
        # a real answer with a wrong one, which is the trade this module refuses.
        #
        # Both tuples are expanded the same way, which is what keeps `_paired_int`'s
        # index pairing honest: index n of limit and usage stay the same cgroup.
        relative = self._relative_cgroup(proc_self_cgroup_path)
        self._cgroup_limit_paths = FitSupport._with_nested(cgroup_limit_paths, relative)
        self._cgroup_usage_paths = FitSupport._with_nested(cgroup_usage_paths, relative)
        self._cgroup_swap_limit_paths = FitSupport._with_nested(cgroup_swap_limit_paths, relative)
        self._cgroup_swap_usage_paths = FitSupport._with_nested(cgroup_swap_usage_paths, relative)

    def _physical_total(self) -> int:
        """The host's physical memory, read by the family probe (#383, sub-doctrine 10.e)
        through this sampler's own reader and path, so a cgroup limit still overrides it."""
        probe = self._probe
        if probe is None:
            # Imported here for the reason DarwinMemorySampler._physical_total gives.
            from vibey.infrastructure.runners.services.memory_probe import MemoryProbe

            probe = MemoryProbe(
                platform_name="linux", reader=self._reader.read, meminfo_path=self._meminfo_path
            )
        return probe.total_bytes() or 0

    def _relative_cgroup(self, path: str) -> str:
        """This process's cgroup path relative to its hierarchy root, or `""`.

        `/proc/self/cgroup` lists one line per hierarchy: cgroup v2 writes a single
        `0::/some/path`, v1 writes `N:controller,controller:/some/path`. The memory
        controller's line is preferred and the v2 line is the fallback, because a v1
        memory path is the one that belongs under a v1 memory mount.

        `""` for the root, for an unreadable file, and for anything unparsed -- all of
        which mean "add nothing", leaving the configured paths exactly as they were.
        """
        raw = self._reader.read(path)
        if raw is None:
            return ""
        unified = ""
        for line in raw.splitlines():
            parts = line.split(":", 2)
            if len(parts) != 3:
                continue
            controllers, relative = parts[1], parts[2].strip()
            if relative in ("", "/"):
                continue
            if "memory" in controllers.split(","):
                return relative
            if controllers == "" and not unified:
                unified = relative
        return unified

    def sample(self) -> Machine:
        fields = self._meminfo()
        total = self._physical_total()
        # MemAvailable is the kernel's own answer to "what could a new process get?" and
        # is the right number here; MemFree, which ignores reclaimable cache, is only the
        # fallback for a kernel too old to publish it.
        free = fields.get("MemAvailable", fields.get("MemFree", 0))
        swap_total = fields.get("SwapTotal", 0)
        swap_used = max(swap_total - fields.get("SwapFree", 0), 0)

        limit, version = self._first_int(self._cgroup_limit_paths)
        if limit is not None and (total <= 0 or limit < total):
            # Limit and usage are read as a matched pair: index n of each tuple is the
            # same cgroup version, so a v2 limit is only ever reduced by a v2 usage. Read
            # independently, a hybrid host with both hierarchies mounted could subtract a
            # v1 cgroup's usage from a v2 cgroup's limit -- two different accounting
            # scopes, and the error runs towards a larger free figure.
            usage = self._paired_int(self._cgroup_usage_paths, version)
            if usage is None:  # noqa: SIM108  the long comment belongs with the branch it explains
                # No usage reading means free memory inside this cgroup was never
                # measured, and an unmeasured figure is zero rather than the whole limit.
                # The host's MemAvailable is not a smaller ceiling to fall back on: it
                # describes the host's accounting scope, not this cgroup's, so capping it
                # at the limit would report a full container as entirely free -- which
                # inflates the ceiling, the one direction doctrine 10 forbids, and which
                # `test_a_cgroup_limit_is_read_even_when_proc_meminfo_is_not` already
                # answers with zero for the same reason.
                free = 0
            else:
                free = max(limit - usage, 0)
            total = limit
            # The host's paging space is not this container's to claim.
            swap_total = self._first_int(self._cgroup_swap_limit_paths)[0] or 0
            swap_used = min(self._first_int(self._cgroup_swap_usage_paths)[0] or 0, swap_total)

        return Machine(
            total_gb=round(total / 1e9, 2),
            free_gb=round(free / 1e9, 2),
            swap_used_gb=round(swap_used / 1e9, 2),
            swap_total_gb=round(swap_total / 1e9, 2),
            readable=total > 0,
        )

    def _meminfo(self) -> dict[str, int]:
        """The `/proc/meminfo` keys this calculus needs, in bytes."""
        text = self._reader.read(self._meminfo_path)
        if text is None:
            return {}
        fields: dict[str, int] = {}
        for line in text.splitlines():
            key, _, rest = line.partition(":")
            name = key.strip()
            parts = rest.split()
            if name not in FitSupport._MEMINFO_KEYS or not parts or not parts[0].isdigit():
                continue
            value = int(parts[0])
            if len(parts) > 1 and parts[1].lower() == "kb":
                value *= 1024
            fields[name] = value
        return fields

    def _first_int(self, paths: tuple[str, ...]) -> tuple[int | None, int]:
        """The first of these files that holds a plain integer, with its index in `paths`,
        or `(None, -1)`.

        cgroup v2 writes `max` for "no limit", which is not an integer and so falls
        through to the next path and finally to `None` -- which is the honest answer:
        this hierarchy states no number here. The index comes back with the value so a
        caller can read the file that pairs with it (`_paired_int`) rather than searching
        the companion tuple from the top and landing on a different cgroup version.
        """
        for index, path in enumerate(paths):
            raw = self._reader.read(path)
            if raw is not None and raw.strip().isdigit():
                return int(raw.strip()), index
        return None, -1

    def _paired_int(self, paths: tuple[str, ...], index: int) -> int | None:
        """The integer at `index` of `paths` -- the file belonging to the same cgroup
        version as the one a limit was just read from -- or `None`.

        A caller that overrides one path tuple and not the other can leave `index` past
        the end of this one; that hierarchy simply publishes no such file here.
        """
        if index >= len(paths):
            return None
        raw = self._reader.read(paths[index])
        if raw is None or not raw.strip().isdigit():
            return None
        return int(raw.strip())
