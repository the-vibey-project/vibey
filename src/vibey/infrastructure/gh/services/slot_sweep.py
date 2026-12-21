# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from vibey.infrastructure.gh.models.host_sample import HostSample
from vibey.infrastructure.gh.services.interfaces.host_memory_sampler_interface import (
    HostMemorySamplerInterface,
)
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.interfaces.slot_server_interface import SlotServerInterface
from vibey.infrastructure.gh.services.interfaces.slot_sweep_interface import SlotSweepInterface
from vibey.infrastructure.gh.services.interfaces.slot_verdict_interface import SlotVerdictInterface
from vibey.infrastructure.gh.services.interfaces.sweep_checkpoint_interface import (
    SweepCheckpointInterface,
)
from vibey.infrastructure.gh.services.memory_watch import MemoryWatch
from vibey.infrastructure.gh.services.slots import Slots
from vibey.infrastructure.gh.services.step_summary import StepSummary


class SlotSweep(SlotSweepInterface):
    """Measures N = 1, 2, 3, ... and stops where the verdict says to.

    One slot is measured twice when `repeat_baseline` is set, so fidelity is judged against
    what the model does when nothing about the run changes -- a batched floating-point
    answer need not be bit-identical, and a bound that assumed it would be refuses N=2 for a
    difference N=1 has too. The runner is stopped after every step and, whatever happens,
    once more at the end. With a `checkpoint`, every completed step is kept at once and a
    step already kept for this very sweep is taken rather than measured again; `on_step`
    hears the record after each one, so a caller can publish partial evidence as it goes.
    """

    def __init__(
        self,
        server: SlotServerInterface,
        sampler: HostMemorySamplerInterface,
        verdict: SlotVerdictInterface,
        replayer: Callable[[OllamaClientInterface, int], Any],
        *,
        production: OllamaClientInterface | None = None,
        max_runs: int = 8,
        repeat_baseline: bool = True,
        extras: Sequence[tuple[int, int]] = (),
        interval_s: float = 1.0,
        log: Callable[[str], None] = lambda line: None,
        settings: Callable[[int], Mapping[str, str]] = lambda parallel: {},
        watch: Callable[..., MemoryWatch] = MemoryWatch,
        idle: Callable[[], bool] | None = None,
        retries: int = 2,
        checkpoint: SweepCheckpointInterface | None = None,
        on_step: Callable[[Mapping[str, Any]], None] = lambda record: None,
    ) -> None:
        self._server = server
        self._sampler = sampler
        self._verdict = verdict
        self._replayer = replayer
        self._production = production
        self._max_runs = max_runs
        self._repeat = repeat_baseline
        self._extras = list(extras)
        self._interval_s = interval_s
        self._log = log
        self._settings = settings
        self._watch = watch
        self._idle = idle
        self._retries = retries
        self._checkpoint = checkpoint
        self._on_step = on_step

    @staticmethod
    def _reading(sample: HostSample) -> dict[str, Any]:
        return {"wired_bytes": sample.wired_bytes, "free_percent": sample.free_percent}

    def measure(self, parallel: int, num_ctx: int, segments: Sequence[Any]) -> dict[str, Any]:
        rest = self._sampler.sample()
        client = self._server.start(parallel)
        try:
            runtime = client.version()
            replayer = self._replayer(client, num_ctx)
            warm = replayer.warm()
            if not warm.ok:
                raise RuntimeError(
                    f"the model did not load at {parallel} slot(s), context {num_ctx}: {warm.error}"
                )
            loaded = self._sampler.sample()
            before = self._server.log_facts()
            clients = {"calibration": client}
            if self._production is not None:
                clients["production"] = self._production
            watch = self._watch(self._sampler, clients, interval_s=self._interval_s)
            with watch:
                outcomes = replayer.run(segments, parallel)
            after = self._server.log_facts()
        finally:
            self._server.stop()
        step = StepSummary.build(
            parallel, num_ctx, outcomes, watch.summary(), before, after, self._settings(parallel)
        )
        step["runtime"] = f"ollama {runtime}" if runtime else ""
        step["memory_at_rest"] = self._reading(rest)
        step["memory_loaded"] = self._reading(loaded)
        self._log(
            f"N={parallel} ctx={num_ctx}: {step['ok']}/{step['turns']} ok,"
            f" {step['throughput_turns_per_hour']} turns/h, p50 {step['latency_p50_s']}s,"
            f" p95 {step['latency_p95_s']}s, peak wired"
            f" {round((step['memory'].get('wired_peak_bytes') or 0) / Slots.GB, 2)} GB,"
            f" errors {step['errors']}"
        )
        return step

    def clean(
        self, label: str, parallel: int, num_ctx: int, segments: Sequence[Any]
    ) -> dict[str, Any]:
        """A step measured while the production runner held nothing resident, or the step
        this very sweep already kept under `label`.

        A model loaded on the production runner mid-step is a second model bidding for the
        same memory and accelerator -- measured on 2026-09-24 as Metal command-buffer
        failures in the calibration runner seconds after another client loaded one. That
        reading describes the contention, not the device, so it is discarded: the sweep waits
        for production to idle and measures the step again, up to `retries` times, and marks
        the step `contaminated` when it never gets a clean reading.
        """
        kept = self._checkpoint.load(label) if self._checkpoint is not None else None
        if kept is not None:
            self._log(f"{label}: taken from the checkpoint, not measured again")
            return kept
        discarded = 0
        while True:
            step = self.measure(parallel, num_ctx, segments)
            foreign = step["memory"].get("residency", {}).get("production", {}).get("models")
            if not foreign:
                break
            discarded += 1
            self._log(f"{label}: the production runner held {foreign} resident; reading discarded")
            if discarded > self._retries or self._idle is None or not self._idle():
                step["contaminated"] = True
                break
        step["discarded_attempts"] = discarded
        if self._checkpoint is not None and not step.get("contaminated"):
            self._checkpoint.save(label, step)
        return step

    def run(
        self, segments: Sequence[Any], context_window: int, fingerprint: Mapping[str, Any]
    ) -> dict[str, Any]:
        record: dict[str, Any] = {
            "fingerprint": dict(fingerprint),
            "steps": [],
            "extras": [],
            "contaminated": False,
        }
        try:
            for parallel in range(1, self._max_runs + 1):
                step = self.clean(str(parallel), parallel, context_window, segments)
                if parallel == 1 and self._repeat and not step.get("contaminated"):
                    repeat = self.clean("1-repeat", 1, context_window, segments)
                    record["baseline_repeat"] = repeat
                    record["self_consistency"] = StepSummary.agreement(repeat, step)
                    record["contaminated"] = bool(repeat.get("contaminated"))
                if parallel > 1:
                    step["fidelity"] = StepSummary.agreement(step, record["steps"][0])
                record["steps"].append(step)
                record["contaminated"] = bool(record["contaminated"] or step.get("contaminated"))
                self._on_step(record)
                if record["contaminated"]:
                    self._log(
                        "stopping: no clean reading could be taken beside the production runner"
                    )
                    break
                judgement = self._verdict.judge(record)
                if judgement["stop"]:
                    self._log(f"stopping: {judgement['stop']}")
                    break
            for parallel, num_ctx in () if record["contaminated"] else self._extras:
                extra = self.clean(f"extra-{parallel}@{num_ctx}", parallel, num_ctx, segments)
                extra["fidelity"] = StepSummary.agreement(extra, record["steps"][0])
                record["extras"].append(extra)
                record["contaminated"] = bool(record["contaminated"] or extra.get("contaminated"))
                self._on_step(record)
        finally:
            self._server.stop()
        record["judgement"] = self._verdict.judge(record)
        return record
