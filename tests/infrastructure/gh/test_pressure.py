# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Pressure samplers over recorded samples (#795). Nothing here reads this machine."""

import sys

import pytest

from vibey.infrastructure.gh.models.machine import Machine
from vibey.infrastructure.gh.models.pressure_reading import PressureReading
from vibey.infrastructure.gh.services.darwin_pressure_sampler import DarwinPressureSampler
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.free_fraction import FreeFraction
from vibey.infrastructure.gh.services.interfaces.darwin_pressure_sampler_interface import (
    DarwinPressureSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.free_fraction_interface import (
    FreeFractionInterface,
)
from vibey.infrastructure.gh.services.interfaces.linux_pressure_sampler_interface import (
    LinuxPressureSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.pressure_sampler_interface import (
    PressureSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.pressure_samplers_interface import (
    PressureSamplersInterface,
)
from vibey.infrastructure.gh.services.linux_pressure_sampler import LinuxPressureSampler
from vibey.infrastructure.gh.services.pressure_samplers import PressureSamplers

# Recorded 2026-09-22 on an arm64 Mac, macOS 26.6.2 (verbatim from issue #795).
DARWIN_VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                                   187161.
Pages active:                                 538410.
Pages inactive:                               522804.
Pages speculative:                             17000.
Pages throttled:                                   0.
Pages wired down:                             189546.
Pages purgeable:                                1722.
"Translation faults":                     3035804666.
Pages copy-on-write:                       250964102.
Pages zero filled:                        1221554261.
Pages reactivated:                         385926885.
Pages purged:                               26124677.
File-backed pages:                            203350.
Anonymous pages:                              874864.
Pages stored in compressor:                  1098728.
Pages occupied by compressor:                  60412.
Decompressions:                            552331508.
Compressions:                              601961380.
Pageins:                                    80488109.
Pageouts:                                     421167.
Swapins:                                    33787095.
Swapouts:                                   38466088.
Pages tagged:                                 106823.
Pages tagged resident:                         97938.
Pages tagged compressed:                        8885.
Pages tag-storage:                             49152.
Pages tag-storage holding tags:                 4242.
Pages tag-storage free:                         1161.
Pages tag-storage non-tag pageable:            43716.
Pages tag-storage non-tag wired:                  33.
Bytes of compressed tags:                    1302848.
Tagged compressions:                        11427044.
Tagged decompressions:                      11267980.
"""
DARWIN_LOADAVG = "{ 2.78 3.45 3.39 }\n"
DARWIN_LOGICAL_CPUS = "10\n"
DARWIN_PMSET_APPLE_SILICON = (
    "Note: No thermal warning level has been recorded\n"
    "Note: No performance warning level has been recorded\n"
    "Note: No CPU power status has been recorded\n"
)
# The form Intel Macs print (not recorded on the arm64 host above).
DARWIN_PMSET_INTEL = (
    "CPU_Scheduler_Limit \t= 100\nCPU_Available_CPUs \t= 8\nCPU_Speed_Limit \t= 70\n"
)
# The kernel's own formats (proc(5), cgroup v2 cpu.max, the thermal sysfs zone); no
# Arch host was available to record from.
LINUX_FILES = {
    "/proc/vmstat": "nr_free_pages 1995413\npswpin 1024\npswpout 2048\npgmajfault 3141\n",
    "/proc/loadavg": "0.52 0.58 0.59 2/1203 45123\n",
    "/sys/devices/system/cpu/online": "0-15\n",
    "/sys/fs/cgroup/cpu.max": "max 100000\n",
    "/sys/class/thermal/thermal_zone0/temp": "45000\n",
    "/sys/class/thermal/thermal_zone0/trip_point_0_temp": "100000\n",
}
MAC = Machine(total_gb=25.77, free_gb=11.63, swap_used_gb=0.0, swap_total_gb=0.0)
ARCH = Machine(total_gb=32.77, free_gb=8.19, swap_used_gb=0.0, swap_total_gb=2.15)
UNREADABLE = Machine(0.0, 0.0, 0.0, 0.0, readable=False)


class FakeFiles:
    """The read seam: a file not in the mapping does not exist."""

    def __init__(self, files: dict[str, str]) -> None:
        self.files = files

    def read(self, path: str) -> str | None:
        return self.files.get(path)


class RecordedCommands:
    """The command seam: any argv without a recording prints nothing."""

    def __init__(self, outputs: dict[tuple[str, ...], str]) -> None:
        self.outputs = outputs
        self.asked: list[tuple[str, ...]] = []

    def __call__(self, argv: tuple[str, ...]) -> str:
        self.asked.append(argv)
        return self.outputs.get(argv, "")


class FixedMachine:
    def __init__(self, machine: Machine) -> None:
        self.machine = machine

    def sample(self) -> Machine:
        return self.machine


def _mac_commands(pmset: str) -> RecordedCommands:
    return RecordedCommands(
        {
            ("vm_stat",): DARWIN_VM_STAT,
            ("sysctl", "-n", "vm.loadavg"): DARWIN_LOADAVG,
            ("sysctl", "-n", "hw.logicalcpu"): DARWIN_LOGICAL_CPUS,
            ("pmset", "-g", "therm"): pmset,
        }
    )


def _linux(files: dict[str, str]) -> PressureReading:
    return LinuxPressureSampler(FakeFiles(files), machine_sampler=FixedMachine(ARCH)).sample()


def test_the_samplers_declare_their_seams() -> None:
    linux = LinuxPressureSampler(FakeFiles({}), machine_sampler=FixedMachine(ARCH))
    darwin = DarwinPressureSampler(RecordedCommands({}), machine_sampler=FixedMachine(MAC))

    assert isinstance(linux, LinuxPressureSamplerInterface)
    assert isinstance(darwin, DarwinPressureSamplerInterface)
    assert isinstance(linux, PressureSamplerInterface)
    assert isinstance(darwin, PressureSamplerInterface)
    assert isinstance(FreeFraction(), FreeFractionInterface)
    assert isinstance(PressureSamplers(), PressureSamplersInterface)


def test_macos_reads_the_recorded_sample() -> None:
    commands = _mac_commands(DARWIN_PMSET_APPLE_SILICON)

    reading = DarwinPressureSampler(commands, machine_sampler=FixedMachine(MAC)).sample()

    assert reading == PressureReading(0.4513, 38466088, 2.78, 10.0, None, "darwin")
    assert sorted(commands.asked) == sorted(commands.outputs)


def test_an_intel_mac_states_its_speed_limit() -> None:
    sampler = DarwinPressureSampler(
        _mac_commands(DARWIN_PMSET_INTEL), machine_sampler=FixedMachine(MAC)
    )

    assert sampler.sample().thermal == 0.7


def test_a_mac_that_answers_nothing_states_nothing() -> None:
    sampler = DarwinPressureSampler(RecordedCommands({}), machine_sampler=FixedMachine(UNREADABLE))

    assert sampler.sample() == PressureReading(None, None, None, None, None, "darwin")


def test_arch_linux_reads_its_kernel_files() -> None:
    assert _linux(LINUX_FILES) == PressureReading(0.2499, 2048, 0.52, 16.0, 1.0, "linux")


@pytest.mark.parametrize(
    ("cpu_max", "online", "cpus"),
    [
        ("200000 100000\n", "0-15\n", 2.0),
        ("400000 100000\n", "0-1\n", 2.0),
        ("garbage\n", "0-15\n", 16.0),
        ("200000 0\n", "0-15\n", 16.0),
        ("150000 100000\n", None, 1.5),
    ],
)
def test_a_cgroup_quota_below_the_online_cpus_wins(
    cpu_max: str, online: str | None, cpus: float
) -> None:
    files = {"/sys/fs/cgroup/cpu.max": cpu_max}
    if online is not None:
        files["/sys/devices/system/cpu/online"] = online

    assert _linux(files).cpus == cpus


@pytest.mark.parametrize(
    ("online", "cpus"),
    [("0-3,6,8-9\n", 7.0), ("3-1\n", None), ("x\n", None), ("1-x\n", None), ("\n", None)],
)
def test_online_cpu_ranges_are_counted_or_refused(online: str, cpus: float | None) -> None:
    assert _linux({"/sys/devices/system/cpu/online": online}).cpus == cpus


def test_a_zone_at_its_trip_point_is_throttled() -> None:
    hot = LINUX_FILES | {"/sys/class/thermal/thermal_zone0/temp": "101000\n"}
    blind = {k: v for k, v in LINUX_FILES.items() if not k.endswith("/temp")}

    assert _linux(hot).thermal == 0.0
    assert _linux(blind).thermal is None


def test_linux_files_that_state_nothing_give_none() -> None:
    reading = _linux({"/proc/vmstat": "pgpgin 1\n", "/proc/loadavg": "\n"})

    assert (reading.swapouts, reading.load_1m, reading.cpus, reading.thermal) == (
        None,
        None,
        None,
        None,
    )
    assert _linux({"/proc/loadavg": "busy\n"}).load_1m is None


def test_linux_free_memory_is_the_fits_own_reading() -> None:
    meminfo = "MemTotal: 32000000 kB\nMemAvailable: 8000000 kB\n"
    sampler = LinuxPressureSampler(FakeFiles({FitSupport.LINUX_MEMINFO_PATH: meminfo}))

    assert sampler.sample().free_fraction == 0.2499


def test_the_default_seams_are_the_fits() -> None:
    LinuxPressureSampler()
    DarwinPressureSampler(RecordedCommands({}))

    assert DarwinPressureSampler._run_through_fit((sys.executable, "-c", "print(7)")) == "7\n"


def test_the_sampler_is_the_one_that_can_read_this_kind_of_machine() -> None:
    samplers = PressureSamplers()

    assert isinstance(samplers.for_platform("linux"), LinuxPressureSampler)
    assert isinstance(samplers.for_platform("darwin"), DarwinPressureSampler)
    assert isinstance(samplers.for_platform(), PressureSamplerInterface)


def test_what_is_not_a_number_is_none() -> None:
    commands = RecordedCommands(
        {
            ("sysctl", "-n", "vm.loadavg"): "{ busy }\n",
            ("sysctl", "-n", "hw.logicalcpu"): "0\n",
        }
    )

    reading = DarwinPressureSampler(commands, machine_sampler=FixedMachine(MAC)).sample()

    assert (reading.load_1m, reading.cpus) == (None, None)
