# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from pathlib import Path

from vibey.infrastructure.gh.models.observation import Observation
from vibey.infrastructure.gh.services.interfaces.fitloop_interface import FitloopInterface


class Fitloop(FitloopInterface):
    """The fit calculus as a running control loop, with its reasoning kept (#263).

    `fit` measures both sides and decides once. This closes the loop around it: every
    completed operation feeds its own timing back, the constants are re-fitted from a
    rolling window rather than assumed, and **every decision is written down with the
    inputs that produced it** — so an admission can be explained months later instead of
    being re-derived from a shrug.

    Three properties are the point.

    **Self-adjusting.** The window is bounded, so the estimate tracks what the machine is
    doing *now*. A model that was swapped out, a machine that gained free memory, a run of
    unusually large payloads — each moves τ and s within a few operations rather than
    being averaged into irrelevance by history.

    **Reconstructible.** The journal records the whole basis of each decision: the
    projection, the constants, the queue, the payload, the deadline. Recording only the
    verdict would leave "why was this deferred?" unanswerable, which is the state doctrine
    7 exists to prevent.

    **Bounded.** This loop does not resize swap, and that is deliberate rather than
    unfinished. #263 asks for headroom to be scaled autonomously; growing paging space is
    an irreversible act on somebody's machine, and the floor rule puts irreversible acts
    in a human's hands. So the loop computes exactly what to change, says so loudly, and
    stops there. `recommendation()` is the output; acting on it is the operator's.

    At the floor — a model the machine cannot host at all — it stops adjusting and says
    so in plain words, in under one service time, which is what doctrine 10's
    clarification requires of it.
    """

    JOURNAL_ENV = "VIBEY_GH_FIT_JOURNAL"

    DEFAULT_JOURNAL = Path("~/.local/state/vibey-gh/fit.jsonl")

    _UNSET: object = object()

    @staticmethod
    def recorded_observations(journal: Path, model: str | None = None) -> list[Observation]:
        """Measurements a previous run wrote, so constants carry across invocations.

        Only entries a caller recorded through `observe()` are returned — never a decision's
        *projection*. Feeding a projection back as a measurement would let the estimate
        confirm its own guesses and drift from the machine while growing more confident.

        With `model`, only that model's measurements. One machine-wide journal holds every
        model the runner serves, and τ for a 14B model says nothing about a 70B one — mixing
        them would fit a service time that belongs to neither.

        A missing, unreadable, or partly corrupt journal yields what it can rather than
        raising: an admission controller that will not run because its own logbook is
        damaged has made observability a single point of failure.
        """
        try:
            lines = journal.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        samples: list[Observation] = []
        for line in lines:
            try:
                entry = json.loads(line)
                if entry.get("kind") != "observation":
                    continue
                if model is not None and entry.get("model") != model:
                    continue
                samples.append(
                    Observation(
                        payload_bytes=int(entry["payload_bytes"]),
                        elapsed_s=float(entry["elapsed_s"]),
                        concurrent=int(entry["concurrent"]),
                    )
                )
            except (json.JSONDecodeError, AttributeError, KeyError, TypeError, ValueError):
                continue
        return samples

    DEFAULT_WINDOW = 64
