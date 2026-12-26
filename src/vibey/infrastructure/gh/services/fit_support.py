# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess
import sys
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.gh.services.graded_estimator import GradedEstimator
from vibey.infrastructure.gh.services.interfaces.graded_estimator_interface import (
    GradedEstimatorInterface,
)
from vibey.infrastructure.gh.services.interfaces.memory_sampler_interface import (
    MemorySamplerInterface,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    pass
    from vibey.infrastructure.gh.models.fit import Fit
from vibey.infrastructure.gh.models.machine import Machine
from vibey.infrastructure.gh.models.model import Model
from vibey.infrastructure.gh.models.observation import Observation
from vibey.infrastructure.gh.services.estimate import Estimate
from vibey.infrastructure.gh.services.interfaces.fit_support_interface import FitSupportInterface


class FitSupport(FitSupportInterface):
    """The fit calculus (#263): both sides of the fit, measured continuously.

    Doctrine 10's hardware-decomposition clarification says to read the specs of the
    hardware the code actually runs on AND the specs of the model actually wanted on
    it — fully, honestly, in detail — then decompose work until each piece fits, down
    to the floor of the lowest hardware that can run that model, and beyond the floor
    to fail loudly to a human rather than silently.

    This module is that clarification as a running control loop rather than a one-time
    preflight. It samples both sides, keeps a rolling estimate of the two constants
    that govern everything, projects whether a piece of work fits a deadline, and says
    `admit`, `defer`, or `floor` with the arithmetic that justifies the answer.

    The constants, measured on a live machine (24 GB, qwen2.5-coder:14b at 9.7 GB):

    - **s** — effective parallelism, total generation-seconds ÷ wall seconds. Measured
      at 3.1 across a six-way rung, not the 2 a naive throughput reading suggested;
      payload size, not queue depth, governed wall time.
    - **τ** — service time, a *distribution* (58s–206s observed) that scales with
      payload size, so it is estimated as `base + rate × bytes` from what actually ran.

    Everything else follows: `wall(N) ≈ W(N)/s`, and a job fails when its projected
    wait plus service exceeds the caller's deadline.

    **This module never resizes swap by itself.** It computes what headroom the
    projection needs and reports it; growing paging space is an irreversible act on
    someone's machine, and Article III's bounded delegation puts that in a human's
    hands. `recommendation()` is the output; acting on it is the operator's call.
    """

    ADMIT = "admit"

    DEFER = "defer"

    FLOOR = "floor"

    _PAGE_KEYS = (
        "Pages free",
        "Pages active",
        "Pages inactive",
        "Pages wired down",
        "Pages occupied by compressor",
    )

    LINUX_MEMINFO_PATH = "/proc/meminfo"

    LINUX_PROC_SELF_CGROUP = "/proc/self/cgroup"

    LINUX_CGROUP_MEMORY_LIMIT_PATHS = (
        "/sys/fs/cgroup/memory.max",  # cgroup v2
        "/sys/fs/cgroup/memory/memory.limit_in_bytes",  # cgroup v1
    )

    LINUX_CGROUP_MEMORY_USAGE_PATHS = (
        "/sys/fs/cgroup/memory.current",
        "/sys/fs/cgroup/memory/memory.usage_in_bytes",
    )

    LINUX_CGROUP_SWAP_LIMIT_PATHS = ("/sys/fs/cgroup/memory.swap.max",)

    LINUX_CGROUP_SWAP_USAGE_PATHS = ("/sys/fs/cgroup/memory.swap.current",)

    _MEMINFO_KEYS = ("MemTotal", "MemAvailable", "MemFree", "SwapTotal", "SwapFree")

    OLLAMA_URL_ENV = "VIBEY_OLLAMA_URL"

    DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"

    DEFAULT_OLLAMA_TIMEOUT_S = 10

    DEFAULT_CONTEXT_FLOOR_TOKENS = 4096

    DEFAULT_CONTEXT_CEILING_TOKENS = 65536

    DEFAULT_CHARS_PER_TOKEN = 3

    MAX_CHARS_PER_TOKEN = 8

    DEFAULT_CONTEXT_RESERVE_TOKENS = 16384

    @staticmethod
    def _with_nested(paths: tuple[str, ...], relative: str) -> tuple[str, ...]:
        """Each path preceded by its equivalent inside `relative`, the caller's own cgroup.

        `/sys/fs/cgroup/memory.max` with `/docker/abc` becomes
        `/sys/fs/cgroup/docker/abc/memory.max`, which is where a container's real limit sits;
        the original follows it, so a host that is at the hierarchy root is unaffected and a
        derived path that does not exist simply falls through.

        Derived from the CONFIGURED paths rather than from constants, so a caller that mounts
        its hierarchy elsewhere keeps that choice and gains this one (ADR-0018).
        """
        if not relative:
            return paths
        nested: list[str] = []
        for path in paths:
            directory, _, name = path.rpartition("/")
            nested.extend((f"{directory}/{relative.strip('/')}/{name}", path))
        return tuple(nested)

    @staticmethod
    def _run(*cmd: str, process: Callable[..., Any] | None = None) -> str:
        try:
            proc = (process or subprocess.run)(
                cmd, capture_output=True, text=True, timeout=20, check=False
            )
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return proc.stdout if proc.returncode == 0 else ""

    @staticmethod
    def machine_sampler(
        platform_name: str = "", *, run: Callable[..., str] | None = None
    ) -> MemorySamplerInterface:
        """The sampler that can actually read this machine.

        Module-level for the reason given on `sample_machine`; it is the selection itself,
        kept nameable so the choice can be asserted directly instead of inferred from a
        reading that differs on every machine the suite runs on.

        `platform_name` defaults to this interpreter's own `sys.platform`, and is a parameter
        so either sampler can be asked for from either kind of machine.
        """
        from vibey.infrastructure.gh.services.darwin_memory_sampler import DarwinMemorySampler
        from vibey.infrastructure.gh.services.linux_memory_sampler import LinuxMemorySampler

        system = platform_name or sys.platform
        if system.startswith("linux"):
            return LinuxMemorySampler()
        return DarwinMemorySampler(run=run)

    @staticmethod
    def sample_machine(
        platform_name: str = "", *, run: Callable[..., str] | None = None
    ) -> Machine:
        """Read the hardware side on whichever machine this actually is.

        Module-level, and deliberately so under ADR-0016: this name is `vibey_gh`'s published
        entry point into the fit calculus -- `cli.py` and `fitloop.py` already import it by
        name, and adopters call it -- so it stays a function and does nothing but ask the
        right sampler. Every measurement lives in a class with a declared seam.
        """
        return FitSupport.machine_sampler(platform_name, run=run).sample()

    @staticmethod
    def sample_model(
        name: str,
        base_url: str | None = None,
        *,
        run: Callable[..., str] | None = None,
        which: Callable[[str], str | None] | None = None,
    ) -> Model | None:
        """Read the model side from the runner itself. None when the runner does not hold the
        model or cannot be read — the caller must not proceed on an assumed model (doctrine 10).

        Module-level for the same reason as `sample_machine`: it is the published entry point
        `cli.py` and adopters already call by name, so it stays a function and does nothing
        but ask `OllamaModelSampler`. `base_url` defaults to `VIBEY_OLLAMA_URL`, then to
        `DEFAULT_OLLAMA_URL`.
        """
        from vibey.infrastructure.gh.services.ollama_model_sampler import OllamaModelSampler

        return OllamaModelSampler(base_url, run=run, which=which).sample(name)

    @staticmethod
    def estimate_from(
        observations: list[Observation],
        floor_slots: float = 1.0,
        *,
        estimator: GradedEstimatorInterface | None = None,
    ) -> Estimate:
        """Fit s and τ to what actually ran.

        τ is `base + rate × KB` by least squares when the payload sizes differ; a
        single size cannot separate the two terms, so it all goes to `base` and the
        rate stays zero rather than being invented. s is total generation-seconds over
        wall-equivalent seconds, which is what the rung data actually measures.

        τ is fitted by the family's one graded estimator (`vibey.infrastructure.gh.models.estimation`, #88/#134)
        rather than by arithmetic of its own; this function keeps only what is the fit's --
        the slots, and the rounding its callers have always seen. `estimator` replaces it
        for a caller that needs another (a test, or a quantity that may go negative).
        """
        if not observations:
            return Estimate(slots=floor_slots, base_s=0.0, rate_s_per_kb=0.0, samples=0)

        samples = [o.sample for o in observations]
        line = (GradedEstimator() if estimator is None else estimator).fit(samples)
        n = line.n
        concurrent = max((o.concurrent for o in observations), default=1)
        slots = max(float(min(concurrent, n)), floor_slots)
        return Estimate(
            slots=round(slots, 2),
            base_s=round(line.intercept, 1),
            rate_s_per_kb=round(line.slope, 3),
            samples=n,
        )

    @staticmethod
    def saturating_wait(service_s: float, queue_depth: int, slots: float) -> float:
        """Projected wait, superlinear in queue depth.

        A linear model — `service × queue/slots` — is what this module shipped with, and
        a stress escalation falsified it within one rung: measured latency grew 22 s per
        added job through twelve concurrent, then 59 s per job by sixteen. Linear
        projection under-predicts exactly where accuracy matters, so an admission rule
        built on it admits work that then times out — the failure this module exists to
        prevent.

        The correction keeps the shape a queue actually has. With load factor
        ρ = queue/slots, wait grows as ρ(1 + ρ): linear while the runner has slack,
        quadratic once it does not. That reproduces the observed slope growth far better
        than a line, and it is labelled for what it is — an empirical fit, refitted from
        observations, never trusted as a law.
        """
        if slots <= 0:
            return 0.0
        rho = queue_depth / slots
        return service_s * rho * (1 + rho)

    @staticmethod
    def headroom_gb(machine: Machine, model: Model, slots: float) -> float:
        """Paging headroom the projection wants: one resident model plus a per-slot
        context share, less what is already available. Zero means the fit is
        comfortable and nothing needs to grow."""
        per_slot = model.size_gb * 0.1 * max(slots - 1, 0)
        wanted = model.size_gb + per_slot
        return round(max(wanted - machine.available_gb, 0.0), 2)

    @staticmethod
    def decide(
        machine: Machine,
        model: Model | None,
        est: Estimate,
        *,
        queue_depth: int,
        payload_bytes: int,
        deadline_s: float,
    ) -> Fit:
        """Admit, defer, or declare the floor — with the arithmetic in the reason."""
        from vibey.infrastructure.gh.models.fit import Fit

        notes: list[str] = []
        if model is None:
            return Fit(
                verdict=FitSupport.FLOOR,
                reason=(
                    "the model's own specs could not be read — doctrine 10 forbids"
                    " proceeding on an assumed model; start the runner or name a model"
                    " it holds"
                ),
                projected_wait_s=0.0,
                projected_service_s=0.0,
                headroom_gb=0.0,
                estimate=est,
            )

        if not machine.readable:
            return Fit(
                verdict=FitSupport.FLOOR,
                reason=(
                    "this machine would not state its own memory — doctrine 10 forbids"
                    " projecting onto a machine whose specs could not be read, and a zero"
                    " here is the absence of a measurement rather than an empty machine"
                    " (Linux: neither /proc/meminfo nor a cgroup limit was readable;"
                    " macOS: sysctl and vm_stat answered nothing)"
                ),
                projected_wait_s=0.0,
                projected_service_s=0.0,
                headroom_gb=0.0,
                estimate=est,
            )

        ceiling = machine.total_gb + machine.swap_total_gb
        if ceiling > 0 and model.size_gb > ceiling:
            return Fit(
                verdict=FitSupport.FLOOR,
                reason=(
                    f"{model.name} needs {model.size_gb} GB and this machine cannot reach"
                    f" it: {machine.total_gb} GB of memory plus {machine.swap_total_gb} GB"
                    " of paging space is the absolute ceiling. This is the floor doctrine"
                    " 10 names — failing loudly rather than thrashing"
                ),
                projected_wait_s=0.0,
                projected_service_s=0.0,
                headroom_gb=round(model.size_gb - ceiling, 2),
                estimate=est,
            )

        service = est.service_s(payload_bytes)
        ahead = max(queue_depth, 0)
        wait = round(FitSupport.saturating_wait(service, ahead, est.slots), 1)
        need = FitSupport.headroom_gb(machine, model, est.slots)
        if not model.resident:
            notes.append(
                f"{model.name} is not loaded: {model.size_gb} GB is its weights on disk, a lower"
                " bound on what loading it will occupy — the context's KV cache comes on top"
            )
        if need > 0:
            notes.append(
                f"projection wants {need} GB more headroom than the {machine.available_gb}"
                " GB available — grow paging space before it is needed, not after a stall"
            )
        if est.samples == 0:
            notes.append(
                "no observations yet: τ is unmeasured, so this projection is a floor, not a forecast"
            )

        if wait + service > deadline_s:
            return Fit(
                verdict=FitSupport.DEFER,
                reason=(
                    f"projected {wait}s wait + {service}s service exceeds the {deadline_s}s"
                    f" deadline at s={est.slots}, queue {ahead} — decompose the work or"
                    " wait for a slot"
                ),
                projected_wait_s=wait,
                projected_service_s=service,
                headroom_gb=need,
                estimate=est,
                notes=tuple(notes),
            )
        return Fit(
            verdict=FitSupport.ADMIT,
            reason=(
                f"projected {wait}s wait + {service}s service fits the {deadline_s}s"
                f" deadline at s={est.slots}, queue {ahead}"
            ),
            projected_wait_s=wait,
            projected_service_s=service,
            headroom_gb=need,
            estimate=est,
            notes=tuple(notes),
        )
