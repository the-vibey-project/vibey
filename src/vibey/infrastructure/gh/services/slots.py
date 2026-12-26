# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import subprocess
from collections.abc import Callable, Sequence

from vibey.infrastructure.gh.services.interfaces.slots_interface import SlotsInterface


class Slots(SlotsInterface):
    """How many runs of one local model fit on this device at once -- measured, never assumed.

    Sub-doctrine 8.c runs each loop as one instance fed by a queue, and says of a model on the
    operator's own hardware "one run at a time". Sub-doctrine 8.j says every part of the family
    fits itself to the machine it runs on, by measurement, and that correctness is never traded
    for speed. The number of concurrent runs is exactly such a fit, so this module measures it:

    1. **A corpus of turns.** `CorpusSampler` draws contiguous segments of turns from a turn pool
       -- chat payloads an agent loop sends, rebuilt with the loop's own code -- stratified by
       prompt depth so the deep tail (the turns a halved context would refuse) is always there.
    2. **A sweep.** `SlotSweep` starts a runner at N = 1, 2, 3, ... slots (`SpawnedOllamaServer`),
       replays the corpus with N closed-loop workers (`TurnReplayer`), and samples what the
       hardware charges while it runs (`MemoryWatch`): wired memory, the free share, swap-ins and
       swap-outs, and which models are resident. Every request says `truncate: false` and
       `shift: false`, so a prompt the slot cannot hold is a refusal with a status, never a
       silent loss of its front half. Each completed step is kept at once (`SweepCheckpoint`),
       so an interrupted sweep resumes instead of repeating hours of measurement.
    3. **A verdict.** `SlotVerdict` holds each step to declared bounds -- the wired ceiling, no
       rising swap, no new failure or truncation, no model reload, fidelity at temperature 0
       against the one-slot answers -- and names the ideal N: the smallest that reaches the best
       throughput inside every bound. It stops the sweep when a bound breaks or throughput has
       stopped improving.
    4. **A gate.** The evidence is keyed to a `DeviceFingerprint` (hardware, memory,
       accelerator, OS, runner version, model digest, context window). `SlotGate` answers "how
       many here?" from the evidence for the *current* fingerprint only, re-judged against the
       bounds declared today: no evidence, or evidence for a device this no longer is, means
       one -- said out loud, with a calibration requested so nobody has to remember to ask.

    Everything that touches the machine is behind a seam in
    `vibey.infrastructure.gh.interfaces.slots_interface`, so the logic is tested exactly and the measurement is
    evidence rather than a test.
    """

    EVIDENCE_SCHEMA = "vibey-gh/slot-evidence/1"

    CORPUS_SCHEMA = "vibey-gh/slot-corpus/1"

    POOL_SCHEMA = "vibey-gh/turn-pool/1"

    MEASURED = "measured"

    SLOTS_DIR_ENV = "VIBEY_GH_SLOTS_DIR"

    DEFAULT_SLOTS_DIR = "~/.local/state/vibey-gh/slots"

    DEFAULT_CALIBRATION_PORT = 11435

    GB = 1e9

    Runner = Callable[[Sequence[str]], str]

    @staticmethod
    def _run(
        argv: Sequence[str], process: Callable[..., subprocess.CompletedProcess[str]] | None = None
    ) -> str:
        """Standard output of `argv`, or `""` when it could not run or failed.

        Module-level for the reason `vibey.infrastructure.gh.services.fit_support.FitSupport._run` is: it is the one default every probe
        class takes through its `run` parameter, and a class wrapping a single call would add a
        seam nothing needs.
        """
        try:
            proc = (process or subprocess.run)(
                list(argv), capture_output=True, text=True, timeout=60, check=False
            )
        except (OSError, subprocess.TimeoutExpired):
            return ""
        return proc.stdout if proc.returncode == 0 else ""

    AMD_PCI_VENDOR = "0x1002"

    DRM_CARD_LIMIT = 16
