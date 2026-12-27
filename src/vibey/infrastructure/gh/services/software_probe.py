# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The software material's stability and reliability, read on this machine (#801, #134).

Stability is the share of the distributions `[estimate.pins]` and `[estimate] locked_pins`
declare that are installed at their pinned version -- the version written in the first, the
version the lockfile resolved for the second. Reliability is whether the managed automation matches what the
configuration renders: the drift `vibey-gh check --ci` reports, a yes or no fact. Both are
local reads, so the estimate's offline switch withholds neither.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.services.installed_distributions import InstalledDistributions
from vibey.infrastructure.gh.services.interfaces.software_probe_interface import (
    SoftwareProbeInterface,
)
from vibey.infrastructure.gh.services.lockfile_versions import LockfileVersions
from vibey.infrastructure.gh.services.managed_automation_drift import ManagedAutomationDrift

if TYPE_CHECKING:
    from vibey.infrastructure.gh.models.gh_config import GhConfig
    from vibey.infrastructure.gh.services.interfaces.installed_distributions_interface import (
        InstalledDistributionsInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.lockfile_versions_interface import (
        LockfileVersionsInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.managed_automation_drift_interface import (
        ManagedAutomationDriftInterface,
    )
    from vibey.infrastructure.gh.services.interfaces.stage_interface import StageInterface


class SoftwareProbe(SoftwareProbeInterface):
    """Reads `software.stability` and `software.reliability`. Construction reads nothing."""

    _SHOWN = 3

    def __init__(
        self,
        cfg: GhConfig,
        *,
        pins: Sequence[tuple[str, str]] = (),
        lockfile: LockfileVersionsInterface | None = None,
        distributions: InstalledDistributionsInterface | None = None,
        drift: ManagedAutomationDriftInterface | None = None,
    ) -> None:
        self._cfg = cfg
        self._pins = tuple(pins)
        self._lockfile = LockfileVersions() if lockfile is None else lockfile
        self._distributions = InstalledDistributions() if distributions is None else distributions
        self._drift = ManagedAutomationDrift() if drift is None else drift

    @property
    def pins(self) -> tuple[tuple[str, str], ...]:
        return self._pins

    def measure(
        self, stages: Sequence[StageInterface], *, offline: bool, at: float
    ) -> tuple[Coordinate, Coordinate]:
        del stages, offline  # local reads: the path and the switch change nothing
        return self._stability(at), self._reliability(at)

    def _stability(self, at: float) -> Coordinate:
        expected = {name: frozenset({version}) for name, version in self._pins}
        estimate = self._cfg.estimate
        if estimate.locked_pins:
            try:
                locked = self._lockfile.read(self._cfg.root / estimate.pin_lock)
            except (OSError, ValueError) as exc:
                return self._unstable(
                    f"the lockfile {estimate.pin_lock} could not be read: {exc}", at
                )
            unresolved = [
                name
                for name in estimate.locked_pins
                if self._lockfile.normalise(name) not in locked
            ]
            if unresolved:
                return self._unstable(
                    f"{estimate.pin_lock} resolves no version for {', '.join(unresolved)}, so"
                    " the share held over every pin cannot be measured",
                    at,
                )
            for name in estimate.locked_pins:
                expected[name] = locked[self._lockfile.normalise(name)]
        if not expected:
            return self._unstable(
                "no pins declared: [estimate.pins] names no distribution, so version drift"
                " cannot be measured",
                at,
            )
        drifted: list[str] = []
        for name, versions in expected.items():
            pinned = " or ".join(sorted(versions))
            installed = self._distributions.version(name)
            if installed is None:
                drifted.append(f"{name} pinned {pinned}, not installed")
            elif installed not in versions:
                drifted.append(f"{name} pinned {pinned}, {installed} installed")
        held = len(expected) - len(drifted)
        source = f"pins: {held} of {len(expected)} installed at the pinned version"
        if drifted:
            source += f" — drift: {'; '.join(drifted)}"
        return Coordinate("software", "stability", round(held / len(expected), 4), source, at)

    @staticmethod
    def _unstable(source: str, at: float) -> Coordinate:
        return Coordinate("software", "stability", None, source, at)

    def _reliability(self, at: float) -> Coordinate:
        try:
            problems = self._drift.problems(self._cfg)
        except (OSError, ValueError) as exc:
            return Coordinate(
                "software",
                "reliability",
                None,
                f"the managed automation could not be compared with its configuration: {exc}",
                at,
            )
        if not problems:
            return Coordinate(
                "software",
                "reliability",
                1.0,
                "managed automation matches what the configuration renders (the drift"
                " `vibey-gh check --ci` reports)",
                at,
            )
        shown = "; ".join(problems[: self._SHOWN])
        if len(problems) > self._SHOWN:
            shown += f"; and {len(problems) - self._SHOWN} more"
        return Coordinate(
            "software",
            "reliability",
            0.0,
            f"managed automation drifted from its configuration ({len(problems)} problem(s)):"
            f" {shown}",
            at,
        )
