# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""ETERNITY on this host (#1178).

The envelope is read from this folder's `[eternity]` table in `vibey.toml`; readings come
from vibey-gh's pressure samplers (dogfood, ADR-0017); the single lane is a `flock` on a
sidecar file, so a second worker process on the same host waits instead of doubling the load.
Rest and back-off live in the process: a restarted worker starts without a pending rest.
"""

from __future__ import annotations

import dataclasses
import platform
import time
import tomllib
from collections.abc import Callable, Mapping
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

from vibey.capabilities.runners.models.lock_error import LockError
from vibey.capabilities.runners.services.interfaces.sidecar_lock_interface import (
    SidecarLockInterface,
)
from vibey.capabilities.runners.services.sidecar_lock import SidecarLock
from vibey.domain.engine.models.eternity_envelope import EternityEnvelope
from vibey.domain.engine.models.eternity_hold import EternityHold
from vibey.domain.engine.models.eternity_state import EternityState
from vibey.domain.engine.models.host_reading import HostReading
from vibey.domain.engine.services.eternity_policy import EternityPolicy
from vibey.domain.engine.services.interfaces.eternity_policy_interface import (
    EternityPolicyInterface,
)
from vibey.infrastructure.engine.services.interfaces.host_eternity_gate_interface import (
    HostEternityGateInterface,
)
from vibey.infrastructure.gh.models.pressure_reading import PressureReading
from vibey.infrastructure.gh.services.darwin_pressure_sampler import DarwinPressureSampler
from vibey.infrastructure.gh.services.linux_pressure_sampler import LinuxPressureSampler
from vibey.infrastructure.gh.services.power_sampler import PowerSampler


class HostEternityGate(HostEternityGateInterface):
    """Answers `EternityGateInterface` for this machine."""

    DEFAULT_LOCK = ".local/state/vibey/eternity-lane"

    ENVIRONMENT = "VIBEY_ETERNITY"

    def __init__(
        self,
        envelope: EternityEnvelope,
        *,
        sample: Callable[[], PressureReading],
        power: Callable[[], bool | None] = lambda: None,
        lane: Path,
        clock: Callable[[], float] = time.monotonic,
        lock: SidecarLockInterface | None = None,
        policy: EternityPolicyInterface | None = None,
    ) -> None:
        self._envelope = envelope
        self._sample = sample
        self._power = power
        self._lane = lane
        self._clock = clock
        self._lock = SidecarLock(timeout_seconds=0) if lock is None else lock
        self._policy = EternityPolicy() if policy is None else policy
        self._state = EternityState()
        self._held: AbstractContextManager[None] | None = None
        self._started = 0.0

    @classmethod
    def from_toml(
        cls,
        path: Path,
        *,
        home: Path,
        environ: Mapping[str, str],
        force: bool = False,
        system: str | None = None,
    ) -> HostEternityGate | None:
        """From `path`'s `[eternity]` table, or None while ETERNITY is off."""
        try:
            data: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            data = {}
        table = data.get("eternity", {})
        if not isinstance(table, dict):
            raise ValueError("[eternity] must be a table")
        return cls.from_table(table, home=home, environ=environ, force=force, system=system)

    @classmethod
    def from_table(
        cls,
        table: Mapping[str, Any],
        *,
        home: Path,
        environ: Mapping[str, str],
        force: bool = False,
        system: str | None = None,
    ) -> HostEternityGate | None:
        """An unknown key is refused by name. `force` is the worker's `--eternity`."""
        limits = {field.name for field in dataclasses.fields(EternityEnvelope)}
        unknown = sorted(set(table) - limits - {"enabled", "lock_file"})
        if unknown:
            raise ValueError(f"[eternity] has no key {unknown[0]!r}")
        enabled = table.get("enabled", False)
        if not isinstance(enabled, bool):
            raise ValueError("[eternity] enabled must be true or false")
        raw = environ.get(cls.ENVIRONMENT, "").strip().lower()
        if raw in ("1", "true", "yes", "on"):
            enabled = True
        elif raw in ("0", "false", "no", "off"):
            enabled = False
        if not (enabled or force):
            return None
        envelope = EternityEnvelope(**{key: table[key] for key in limits if key in table})
        lock_file = str(table.get("lock_file", ""))
        lane = Path(lock_file).expanduser() if lock_file else home / cls.DEFAULT_LOCK
        kind = platform.system() if system is None else system
        sampler = LinuxPressureSampler() if kind == "Linux" else DarwinPressureSampler()
        return cls(envelope, sample=sampler.sample, power=PowerSampler(kind).on_ac, lane=lane)

    def admit(self) -> EternityHold | None:
        if self._held is not None:
            return EternityHold("lane", "this worker's one lane is busy")
        now = self._clock()
        if now < self._state.rest_until:
            return EternityHold("rest", f"resting for {self._state.rest_until - now:.0f}s")
        decision = self._policy.judge(self._state, self._reading(), self._envelope, now)
        self._state = decision.state
        if decision.hold is not None:
            return decision.hold
        lane = self._lock.held(self._lane)
        try:
            lane.__enter__()
        except LockError:
            return EternityHold("lane", "another vibey worker holds this host's one lane")
        self._held = lane
        self._started = now
        return None

    def release(self, *, worked: bool) -> None:
        if self._held is None:
            return
        self._held.__exit__(None, None, None)
        self._held = None
        if worked:
            now = self._clock()
            self._state = self._policy.finished(
                self._state, now - self._started, self._envelope, now
            )

    def describe(self) -> list[str]:
        decision = self._policy.judge(
            EternityState(), self._reading(), self._envelope, self._clock()
        )
        limits = self._envelope
        lines = [
            "enabled: one lane at a time",
            f"duty cycle: {limits.duty_cycle:.0%} (never below {limits.duty_floor:.0%})",
            f"limits: free memory >= {limits.free_memory_floor:.0%}, "
            f"load <= {limits.load_ceiling:.2f} per CPU, thermal >= {limits.thermal_floor:.0%}, "
            f"swap <= {limits.swapout_pages_per_minute:.0f} pages a minute"
            f"{', on mains power' if limits.require_ac else ''}",
            f"host now: {'may run' if decision.hold is None else decision.hold.detail}",
        ]
        if decision.unmeasured:
            lines.append(f"unmeasured: {', '.join(decision.unmeasured)}")
        lines.append(f"lane lock: {self._lane}")
        return lines

    def _reading(self) -> HostReading:
        seen = self._sample()
        load = None
        if seen.load_1m is not None and seen.cpus:
            load = seen.load_1m / seen.cpus
        return HostReading(
            free_fraction=seen.free_fraction,
            thermal=seen.thermal,
            load_per_cpu=load,
            swapouts=seen.swapouts,
            on_ac=self._power(),
        )
