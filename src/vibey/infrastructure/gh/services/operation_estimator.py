# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh estimate`: before a run, what can be known about it -- and what cannot (#134).

Issue #134 asks for five answers before any run: whether the job can complete through
the whole pipeline, how long it will take, what it will cost, how close each coordinate
of the state is to peak, and what to adjust first. This is the first slice, and it is
deliberately honest about how little of that is measurable yet:

- **Two coordinates are measured**, both by the fit calculus that already exists:
  hardware availability (can this machine's memory and paging host the local model?) and
  software availability (does the local runner hold that model?). The paper calls the fit
  "the two-coordinate projection of this space", and that is exactly what is used.
- **The other sixteen come from probes** (`probes`, one per material, #134). A
  coordinate no probe measured stays `unknown`, naming what would measure it, and the
  reported confidence falls accordingly. None is defaulted: an unmeasured coordinate that
  quietly read as healthy would turn "we do not know" into "yes" (doctrine 10). The fit's
  two coordinates go in last, so no probe replaces what the fit read.
- **Feasibility is judged along the whole path** from `--from` to `--operation`, with
  agency shortfalls reported first (`vibey.infrastructure.gh.services.feasibility`).
- **Duration** is projected through the family's one graded estimator
  (`vibey.infrastructure.gh.models.estimation`) from the fit journal's own observations, and it is labelled for
  what it is: the local model's service time for one payload. No stage timings are
  recorded in vibey-gh, so the stages' duration is `unknown`.
- **Cost** of the operation, `C(o)`, stays `unknown` until T(o) exists. The billing ledger
  the forecast reads is read here too, and its paid-lane dollars and local-lane
  generation-seconds are shown beside it, each in its own unit.

**Offline by default.** The command reads this machine's memory, and the model runner
only when the runner is on this machine (a loopback address). A runner elsewhere is not
read unless `--online` or `[estimate] offline = false` allows it; its coordinates stay
`unknown` and say why. Every probe is handed the same switch (`offline`): a probe that
would leave the machine does not while it is on, and its coordinates say so.

The estimator writes nothing: the fit journal's observations are read, never appended
to. An estimate is not an admission, and recording it as one would put a projection where
the loop keeps its decisions. A probe that keeps a series of its own measurements may
append those -- measurements, never the estimate -- to the store it was built with.
"""

from __future__ import annotations

import ipaddress
import math
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from urllib.parse import urlsplit

from vibey.infrastructure.gh.models.coordinate import Coordinate
from vibey.infrastructure.gh.models.machine import Machine
from vibey.infrastructure.gh.models.model import Model
from vibey.infrastructure.gh.models.phi_fit import PhiFit
from vibey.infrastructure.gh.services.billing_ledger_reader import BillingLedgerReader
from vibey.infrastructure.gh.services.feasibility_evaluator import FeasibilityEvaluator
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.fitloop import Fitloop
from vibey.infrastructure.gh.services.graded_estimator import GradedEstimator
from vibey.infrastructure.gh.services.interfaces.billing_ledger_reader_interface import (
    BillingLedgerReaderInterface,
)
from vibey.infrastructure.gh.services.interfaces.feasibility_evaluator_interface import (
    FeasibilityEvaluatorInterface,
)
from vibey.infrastructure.gh.services.interfaces.graded_estimator_interface import (
    GradedEstimatorInterface,
)
from vibey.infrastructure.gh.services.interfaces.material_probe_interface import (
    MaterialProbeInterface,
)
from vibey.infrastructure.gh.services.interfaces.memory_sampler_interface import (
    MemorySamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.model_sampler_interface import (
    ModelSamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.operation_estimator_interface import (
    OperationEstimatorInterface,
)
from vibey.infrastructure.gh.services.interfaces.pipeline_interface import PipelineInterface
from vibey.infrastructure.gh.services.measured_cost import MeasuredCost
from vibey.infrastructure.gh.services.ollama_model_sampler import OllamaModelSampler
from vibey.infrastructure.gh.services.operation_estimate import OperationEstimate
from vibey.infrastructure.gh.services.pipeline import Pipeline
from vibey.infrastructure.gh.services.state_vector import StateVector


class OperationEstimator(OperationEstimatorInterface):
    """Measures the fit's two coordinates, judges the path, and projects the local lane.

    Every collaborator is a declared seam with the shipped behaviour as its default
    (ADR-0016, ADR-0018): the machine and model samplers are the fit calculus's own, the
    pipeline is the nine default stages, the evaluator reports agency first, the estimator
    is the family's one graded estimator, and `journal` is where the fit loop already
    keeps its observations (`None` reads none). `probes` measure the other materials, in
    the order given; there are none by default. `billing_ledger` is the ledger whose
    measured cost is shown beside `C(o)` (`None` reads none), through `billing_reader`;
    `billing_cycle` scopes it to one project cycle (`None` takes the whole export).
    `phi_fit` is the fitted duration dilation the repair ranking reads; `None` means no graded
    runs were read, and there is no ranking.
    """

    def __init__(
        self,
        model_name: str,
        *,
        base_url: str | None = None,
        offline: bool = True,
        journal: Path | None = None,
        pipeline: PipelineInterface | None = None,
        evaluator: FeasibilityEvaluatorInterface | None = None,
        estimator: GradedEstimatorInterface | None = None,
        machine_sampler: MemorySamplerInterface | None = None,
        model_sampler: ModelSamplerInterface | None = None,
        runner: Callable[[str], ModelSamplerInterface] | None = None,
        clock: Callable[[], float] | None = None,
        environ: Mapping[str, str] | None = None,
        probes: Sequence[MaterialProbeInterface] = (),
        billing_ledger: Path | None = None,
        billing_reader: BillingLedgerReaderInterface | None = None,
        billing_cycle: int | None = None,
        phi_fit: PhiFit | None = None,
    ) -> None:
        self.model_name = model_name
        self.base_url = OllamaModelSampler.resolve_base_url(base_url, environ=environ)
        self.offline = offline
        self.journal = journal
        self._pipeline: PipelineInterface = Pipeline() if pipeline is None else pipeline
        self._evaluator: FeasibilityEvaluatorInterface = (
            FeasibilityEvaluator() if evaluator is None else evaluator
        )
        self._estimator: GradedEstimatorInterface = (
            GradedEstimator() if estimator is None else estimator
        )
        # Looked up through the module at construction, so the CLI's defaults are exactly
        # the samplers `vibey-gh fit` uses.
        self._machine_sampler: MemorySamplerInterface = (
            FitSupport.machine_sampler() if machine_sampler is None else machine_sampler
        )
        self._model_sampler: ModelSamplerInterface = (
            (runner or OllamaModelSampler)(self.base_url)
            if model_sampler is None
            else model_sampler
        )
        self._clock = clock or time.time
        self._probes: tuple[MaterialProbeInterface, ...] = tuple(probes)
        self.billing_ledger = billing_ledger
        self.billing_cycle = billing_cycle
        self.phi_fit = phi_fit
        self._billing_reader: BillingLedgerReaderInterface = (
            BillingLedgerReader() if billing_reader is None else billing_reader
        )

    @staticmethod
    def is_local(url: str) -> bool:
        """Whether `url` names this machine: `localhost`, a `.localhost` name, or a
        loopback address. Decided from the text alone -- resolving a name to find out
        would itself leave the machine."""
        host = urlsplit(url).hostname or ""
        if host == "localhost" or host.endswith(".localhost"):
            return True
        try:
            return ipaddress.ip_address(host).is_loopback
        except ValueError:
            return False

    def estimate(
        self,
        operation: str,
        *,
        start: str | None = None,
        payload_bytes: int = OperationEstimate.DEFAULT_PAYLOAD_BYTES,
    ) -> OperationEstimate:
        stages = self._pipeline.path(operation, start)
        machine = self._machine_sampler.sample()
        runner_read = not self.offline or self.is_local(self.base_url)
        model = self._model_sampler.sample(self.model_name) if runner_read else None
        at = round(self._clock(), 3)
        state = StateVector.unknown()
        for probe in self._probes:
            state = state.with_measurements(probe.measure(stages, offline=self.offline, at=at))
        # The fit's two coordinates go in last, so no probe ever replaces what the fit read.
        state = state.with_measurements(
            self._fit_coordinates(machine, model, runner_read=runner_read, at=at)
        )
        verdict = self._evaluator.evaluate(state, stages)
        observations = (
            []
            if self.journal is None
            else Fitloop.recorded_observations(self.journal, self.model_name)
        )
        duration = self._estimator.predict([o.sample for o in observations], x=payload_bytes / 1024)
        return OperationEstimate(
            operation=operation,
            start=stages[0].name,
            stages=stages,
            verdict=verdict,
            state=state,
            duration=duration,
            payload_bytes=payload_bytes,
            model=self.model_name,
            runner=self.base_url,
            runner_read=runner_read,
            offline=self.offline,
            journal=self.journal,
            cost=self._measured_cost(),
            phi_fit=self.phi_fit,
        )

    def _measured_cost(self) -> MeasuredCost:
        """Both lanes' history from the billing ledger; an unreadable one is a problem
        the report names, never a zero."""
        if self.billing_ledger is None:
            return MeasuredCost()
        snapshot = self._billing_reader.read(self.billing_ledger, cycle=self.billing_cycle)
        return MeasuredCost(
            paid_dollars=snapshot.usage.dollars,
            generation_seconds=snapshot.usage.generation_seconds,
            window_seconds=snapshot.usage.elapsed_seconds,
            ledger=self.billing_ledger,
            problems=snapshot.problems,
            cycle=self.billing_cycle,
        )

    def _fit_coordinates(
        self, machine: Machine, model: Model | None, *, runner_read: bool, at: float
    ) -> tuple[Coordinate, Coordinate]:
        """Hardware and software availability, read from the fit's two sides.

        Hardware is the machine's ceiling -- memory plus paging, the same ceiling
        `fit.decide` floors against -- over what the model needs, capped at 1. It is 1
        exactly when the fit would not declare the hardware floor, so `estimate` and `fit`
        can never disagree about whether this machine can host the model at all.
        Software is 1 when the runner holds the model, loaded or on disk.
        """
        runner = f"runner at {self.base_url}"
        if not runner_read:
            why = (
                f"{runner} not read: it is not on this machine and the estimate is offline"
                " (pass --online, or set [estimate] offline = false)"
            )
        else:
            why = (
                f"{runner} did not report {self.model_name}: it does not hold it, or could"
                " not be read, and its answer does not say which — so unknown, not zero"
                " (`vibey-gh fit` treats this as the floor)"
            )
        if model is None:
            software = Coordinate("software", "availability", None, why, at)
        else:
            held = "loaded" if model.resident else "on disk, not loaded"
            software = Coordinate(
                "software", "availability", 1.0, f"{runner} holds {model.name} ({held})", at
            )

        if not machine.readable:
            hardware = Coordinate(
                "hardware",
                "availability",
                None,
                "the fit could not read this machine's memory — no reading, not an empty machine",
                at,
            )
        elif model is None:
            hardware = Coordinate(
                "hardware",
                "availability",
                None,
                f"the model's size is unknown, so whether this machine can host it is too: {why}",
                at,
            )
        else:
            ceiling = machine.total_gb + machine.swap_total_gb
            # Rounded DOWN when short, so a model a hair over the ceiling can never display
            # as 1 -- the one reading that would contradict the fit's floor.
            value = (
                1.0
                if model.size_gb <= ceiling
                else math.floor(ceiling / model.size_gb * 10_000) / 10_000
            )
            bound = "" if model.resident else " (weights on disk: a lower bound)"
            hardware = Coordinate(
                "hardware",
                "availability",
                value,
                f"fit: {model.name} needs {model.size_gb} GB{bound} against a {ceiling:.2f} GB"
                f" ceiling ({machine.total_gb} GB memory + {machine.swap_total_gb} GB paging);"
                f" {machine.available_gb} GB available now",
                at,
            )
        return hardware, software
