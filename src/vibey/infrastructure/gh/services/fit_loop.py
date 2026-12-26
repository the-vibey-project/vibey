# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import asdict
from pathlib import Path

from vibey.infrastructure.gh.models.decision import Decision
from vibey.infrastructure.gh.models.fit import Fit
from vibey.infrastructure.gh.models.machine import Machine
from vibey.infrastructure.gh.models.model import Model
from vibey.infrastructure.gh.models.observation import Observation
from vibey.infrastructure.gh.services.estimate import Estimate
from vibey.infrastructure.gh.services.fit_support import FitSupport
from vibey.infrastructure.gh.services.fitloop import Fitloop
from vibey.infrastructure.gh.services.interfaces.fit_loop_interface import FitLoopInterface
from vibey.infrastructure.gh.services.interfaces.model_sampler_interface import (
    ModelSamplerInterface,
)
from vibey.infrastructure.gh.services.ollama_model_sampler import OllamaModelSampler


class FitLoop(FitLoopInterface):
    """A continuously re-fitted admission controller for one model on one machine.

    The model is read from the runner at `base_url` -- else `VIBEY_OLLAMA_URL`, else the
    local default -- which is the runner the work would actually go to. `model_sampler`
    replaces that reader outright (a test, or a runner that is not Ollama); `base_url`
    then only names the runner for whoever reads `loop.base_url`.

    `journal=None` keeps the decisions in memory only. `default_journal()` is where the
    CLI and any other caller that wants the machine-wide loop point it.
    """

    def __init__(
        self,
        model_name: str,
        *,
        journal: Path | None = None,
        window: int = Fitloop.DEFAULT_WINDOW,
        clock: Callable[[], float] | None = None,
        base_url: str | None = None,
        model_sampler: ModelSamplerInterface | None = None,
        model_sampler_factory: Callable[[str], ModelSamplerInterface] | None = None,
        machine_sampler: Callable[[], Machine] | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> None:
        self.model_name = model_name
        self.journal = journal
        self.base_url = OllamaModelSampler.resolve_base_url(base_url, environ=environ)
        self._model_sampler: ModelSamplerInterface = (
            (model_sampler_factory or OllamaModelSampler)(self.base_url)
            if model_sampler is None
            else model_sampler
        )
        self._machine_sampler = machine_sampler
        self._observations: deque[Observation] = deque(maxlen=max(window, 1))
        self._clock = clock or time.time
        self._decisions: list[Decision] = []

    @staticmethod
    def default_journal(environ: Mapping[str, str] | None = None) -> Path:
        """`VIBEY_GH_FIT_JOURNAL` when it is set and not empty, else `DEFAULT_JOURNAL`,
        with `~` expanded."""
        env = os.environ if environ is None else environ
        return Path(env.get(Fitloop.JOURNAL_ENV) or Fitloop.DEFAULT_JOURNAL).expanduser()

    def replay(self) -> int:
        """Load the measurements this loop's journal already holds into its window, and
        say how many there were.

        This is what makes separate processes one loop: each invocation starts from what
        the previous ones measured instead of from nothing. Only this loop's model's
        observations come back, never projections and never another model's timings (see
        `recorded_observations`), and the window still bounds how many of them govern the
        estimate.
        """
        if self.journal is None:
            return 0
        samples = Fitloop.recorded_observations(self.journal, self.model_name)
        self._observations.extend(samples)
        return len(samples)

    # -- measurement ------------------------------------------------------------

    def observe(self, payload_bytes: int, elapsed_s: float, concurrent: int) -> None:
        """Feed one completed operation back into the estimate.

        The calculus is computed for all operations, always — which only means anything
        if every operation reports what it actually cost.

        Journalled under its own `kind`, and read back only from there. A projection must
        never re-enter the loop as if it were a measurement: doing so would let the model
        confirm its own guesses, and the estimate would drift away from the machine while
        looking more confident with every cycle.
        """
        self._observations.append(
            Observation(payload_bytes=payload_bytes, elapsed_s=elapsed_s, concurrent=concurrent)
        )
        self._write(
            {
                "kind": "observation",
                "at": round(self._clock(), 3),
                "payload_bytes": payload_bytes,
                "elapsed_s": elapsed_s,
                "concurrent": concurrent,
                "model": self.model_name,
            }
        )

    @property
    def estimate(self) -> Estimate:
        return FitSupport.estimate_from(list(self._observations))

    @property
    def decisions(self) -> tuple[Decision, ...]:
        return tuple(self._decisions)

    # -- decision ---------------------------------------------------------------

    def admit(
        self,
        *,
        payload_bytes: int,
        deadline_s: float,
        queue_depth: int = 0,
        machine: Machine | None = None,
        model: Model | None | object = Fitloop._UNSET,
    ) -> Fit:
        """Sample both sides, decide, and record the decision with its basis.

        The machine is re-sampled per call rather than cached: free memory moved by three
        points *within* a single stress rung, and an admission made against a stale
        reading is exactly the kind of confident wrong answer this module exists to avoid.
        """
        if machine is None:
            machine = (self._machine_sampler or FitSupport.sample_machine)()
        if model is Fitloop._UNSET:
            model = self._model_sampler.sample(self.model_name)
        resolved = model if isinstance(model, Model) else None
        est = self.estimate
        verdict = FitSupport.decide(
            machine,
            resolved,
            est,
            queue_depth=queue_depth,
            payload_bytes=payload_bytes,
            deadline_s=deadline_s,
        )
        self._record(verdict, est, machine, payload_bytes, deadline_s, queue_depth)
        return verdict

    def _record(
        self,
        verdict: Fit,
        est: Estimate,
        machine: Machine,
        payload_bytes: int,
        deadline_s: float,
        queue_depth: int,
    ) -> None:
        entry = Decision(
            at=round(self._clock(), 3),
            verdict=verdict.verdict,
            reason=verdict.reason,
            payload_bytes=payload_bytes,
            deadline_s=deadline_s,
            queue_depth=queue_depth,
            slots=est.slots,
            base_s=est.base_s,
            rate_s_per_kb=est.rate_s_per_kb,
            samples=est.samples,
            projected_wait_s=verdict.projected_wait_s,
            projected_service_s=verdict.projected_service_s,
            headroom_gb=verdict.headroom_gb,
            free_gb=machine.free_gb,
            model=self.model_name,
            notes=verdict.notes,
        )
        self._decisions.append(entry)
        self._write({"kind": "decision", **asdict(entry)})

    def _write(self, payload: dict[str, object]) -> None:
        if self.journal is None:
            return
        try:
            self.journal.parent.mkdir(parents=True, exist_ok=True)
            with self.journal.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(payload, sort_keys=True) + "\n")
        except OSError:
            # A journal that cannot be written must never take the admission down with
            # it. Losing the record is bad; refusing the work because of it is worse.
            pass

    # -- what the human is asked to do ------------------------------------------

    def recommendation(self) -> str | None:
        """The loudest thing the loop currently wants a human to know, or None.

        The floor outranks headroom: a machine that cannot host the model at all is not
        helped by being told to grow its paging space.
        """
        if not self._decisions:
            return None
        last = self._decisions[-1]
        if last.verdict == FitSupport.FLOOR:
            return f"FLOOR — {last.reason}"
        if last.headroom_gb > 0:
            return (
                f"grow paging space by at least {last.headroom_gb} GB before it is needed:"
                f" the projection for {self.model_name} wants more headroom than the"
                f" {last.free_gb} GB free at the last sample. This loop will not resize"
                " swap by itself — an irreversible change to your machine is yours to make"
            )
        return None
