# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The progress digest: one small document a person's agent can narrate (ADR-0108).

A chat host that drives vibey over MCP or ACP used to stitch `vibey_status`, `vibey_gates`,
`vibey_queue` and `vibey_ledger` together to say "here is what vibey is doing". The digest is
that answer in one call: the project's name and phase, what is running or queued, the last few
notable ledger events in plain words, and each open gate with who may answer it. A gate that
spends money names the host command (`vibey answer <gate id>`), because the agent principal
never holds `spend` (ADR-0100, ADR-0108).

Everything a repository, a worker or the ledger wrote is untrusted data. The sentences are
vibey's own vocabulary; the only strings that pass through are a project's name, a gate's kind,
prompt and options, and a job's kind, each cleaned (control characters stripped, whitespace
collapsed) and capped. No event payload is ever carried: a ledger payload can hold a prompt, a
path or a secret, and a summary has no use for one.

Pure: no I/O, no clock, no network. Declared by `interfaces/hub_digest_interface.py`.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Mapping, Sequence
from typing import Final

from vibey.domain.engine.models.digest_event import DigestEvent
from vibey.domain.engine.models.digest_gate import DigestGate
from vibey.domain.engine.models.digest_job import DigestJob
from vibey.domain.engine.models.digest_project import DigestProject
from vibey.domain.engine.models.event_kind import EventKind
from vibey.domain.engine.models.phase import Phase
from vibey.domain.engine.services.hub_scope_support import HubScopeSupport
from vibey.domain.engine.services.interfaces.hub_digest_interface import HubDigestInterface
from vibey.domain.engine.services.prompt_shield import PromptShield


class HubDigest(HubDigestInterface):
    """Declared by `interfaces/hub_digest_interface.py::HubDigestInterface`."""

    DIGEST_EVENT_LIMIT: Final = 5

    """The most recent notable events a digest tells."""

    DIGEST_GATE_LIMIT: Final = 10

    """The most open gates a digest lists. Each is said in a sentence up to `SPOKEN_GATE_LIMIT`."""

    SPOKEN_GATE_LIMIT: Final = 3

    """How many open gates the text names one by one; the rest are counted."""

    RUNNING_KINDS_LIMIT: Final = 5

    """The most running job kinds a digest names."""

    MAX_NAME_CHARS: Final = 64

    MAX_KIND_CHARS: Final = 40

    MAX_PROMPT_CHARS: Final = 300

    MAX_OPTION_CHARS: Final = 80

    MAX_OPTIONS: Final = 8

    _KIND_RE: Final = re.compile(r"[a-z0-9_]{1,40}")

    _SHIELD: Final = PromptShield()

    NOTABLE_EVENTS: Final[Mapping[EventKind, str]] = {
        EventKind.PHASE_TRANSITIONED: "the project changed phase",
        EventKind.PROJECT_CONFIG_REFRESHED: "the project's settings were refreshed",
        EventKind.VERDICT_RENDERED: "an engine finished a run with a verdict",
        EventKind.CAPACITY_REJECTED: "an engine was out of capacity",
        EventKind.QUESTION_ASKED: "design asked a question",
        EventKind.ANSWER_GIVEN: "a design question was answered",
        EventKind.DECISION_RECORDED: "a design decision was recorded",
        EventKind.FINDING_RAISED: "review raised a finding",
        EventKind.FINDING_RESOLVED: "a finding was resolved",
        EventKind.ARTIFACT_PRODUCED: "an artifact was produced",
        EventKind.SAVEPOINT_CREATED: "a save point was created",
        EventKind.HANDOFF_INITIATED: "work was handed to another engine",
        EventKind.HANDOFF_ACCEPTED: "the next engine accepted the handoff",
        EventKind.GATE_ANSWERED: "a gate was answered",
        EventKind.GATE_WITHDRAWN: "a gate was closed because the project was abandoned",
        EventKind.ENGINE_FAILED_OVER: "work moved to the failover engine",
        EventKind.ENGINE_HANDED_BACK: "work went back to the paid engine",
        EventKind.JOB_FAILED: "a job failed",
        EventKind.PUBLISH_COMPLETED: "the finished work was published",
        EventKind.PUBLISH_SKIPPED: "publishing was skipped",
        EventKind.ULTRA_PASS_COMPLETED: "an improvement pass finished",
    }

    """The ledger events worth saying out loud, and what to say. A kind not here is not asked for,
so a digest is never filled with turns and tool calls. The words are vibey's own."""

    _PHASE_WORDS: Final[Mapping[str, str]] = {
        Phase.INTAKE.value: "intake",
        Phase.DESIGN.value: "design, where vibey asks you questions",
        Phase.VISUAL_DESIGN.value: "visual design",
        Phase.BUILD.value: "build, which runs on its own",
        Phase.REVIEW.value: "review, where you accept or send it back",
        Phase.DEPLOY_DESIGN.value: "deployment design",
        Phase.DEPLOY_EXECUTE.value: "deployment, which runs on its own",
        Phase.DEPLOY_REVIEW.value: "deployment review",
        Phase.DEPLOY.value: "deployment",
        Phase.DONE.value: "done",
        Phase.ABANDONED.value: "abandoned",
    }

    UNKNOWN_PHASE_WORDS: Final = "a phase this vibey does not know"

    _BUDGET_KIND: Final = "budget_exhausted"

    """The spend gate whose answer covers one job, not the project (`BUDGET_GATE_KIND` in
`application/project_budget.py`; the domain may not import it)."""

    _RUNNING: Final = "leased"

    _QUEUED: Final = "ready"

    _WAITING: Final = frozenset({"awaiting_human", "awaiting_capacity"})

    def compose(
        self,
        project: DigestProject | None,
        jobs: Sequence[DigestJob],
        events: Sequence[DigestEvent],
        gates: Sequence[DigestGate],
    ) -> dict[str, object]:
        if project is None:
            return {
                "project": None,
                "work": {"running": 0, "queued": 0, "waiting": 0, "running_kinds": []},
                "recent": [],
                "open_gates": 0,
                "gates": [],
                "text": (
                    "vibey has no project yet. Ask for something to build and vibey will start one."
                ),
            }
        name = self._clean(project.name, HubDigest.MAX_NAME_CHARS)
        running = [job for job in jobs if job.state == HubDigest._RUNNING]
        queued = [job for job in jobs if job.state == HubDigest._QUEUED]
        waiting = [job for job in jobs if job.state in HubDigest._WAITING]
        running_kinds = [self._kind(job.kind) for job in running][: HubDigest.RUNNING_KINDS_LIMIT]
        recent = [self._event(event) for event in events[-HubDigest.DIGEST_EVENT_LIMIT :]]
        listed = [self._gate(gate) for gate in gates[: HubDigest.DIGEST_GATE_LIMIT]]
        document: dict[str, object] = {
            "project": {
                "project_id": project.project_id,
                "name": name,
                "phase": self._kind(project.phase),
                "cycle": project.cycle,
                "max_cycles": project.max_cycles,
            },
            "work": {
                "running": len(running),
                "queued": len(queued),
                "waiting": len(waiting),
                "running_kinds": running_kinds,
            },
            "recent": recent,
            "open_gates": len(gates),
            "gates": listed,
        }
        document["text"] = " ".join(
            (
                self._project_sentence(project, name),
                self._work_sentence(len(running), len(queued), len(waiting), running_kinds),
                self._events_sentence(recent),
                *self._gate_sentences(listed, len(gates)),
                *self._design_sentences(project, name, len(gates)),
            )
        )
        return document

    def _project_sentence(self, project: DigestProject, name: str) -> str:
        words = HubDigest._PHASE_WORDS.get(project.phase, HubDigest.UNKNOWN_PHASE_WORDS)
        return f"{name} is in {words} (cycle {project.cycle} of {project.max_cycles})."

    @staticmethod
    def _work_sentence(running: int, queued: int, waiting: int, kinds: Sequence[str]) -> str:
        if not (running or queued or waiting):
            return "Nothing is running or queued right now."
        parts: list[str] = []
        if running:
            parts.append(f"{running} running ({', '.join(kinds)})")
        if queued:
            parts.append(f"{queued} queued")
        if waiting:
            parts.append(f"{waiting} waiting for a person or a free engine")
        return f"Right now: {', '.join(parts)}."

    @staticmethod
    def _design_sentences(project: DigestProject, name: str, open_gates: int) -> list[str]:
        """DESIGN ends when someone accepts the finished spec, and that is no gate: it is a
        host command, with no chat or MCP tool behind it (ADR-0108). With no question open the
        person may be waiting on exactly that, so it is said."""
        if project.phase != Phase.DESIGN.value or open_gates:
            return []
        return [
            f"If {name}'s design questions are all answered, the person on the host moves it to "
            f"build with `vibey design accept {HubDigest._clean(project.project_id, 36)} --no-visual`; no chat tool "
            "does that, and it refuses while design work is still running."
        ]

    @staticmethod
    def _events_sentence(recent: Sequence[Mapping[str, object]]) -> str:
        if not recent:
            return "Nothing notable has been recorded yet."
        # Newest last, as the ledger lists them; said newest first, so the person hears what
        # just happened before what led to it.
        said = "; ".join(str(item["what"]) for item in reversed(recent))
        return f"Latest, newest first: {said}."

    @staticmethod
    def _gate_sentences(listed: Sequence[Mapping[str, object]], total: int) -> list[str]:
        if not total:
            return ["No gates are open, so nothing is waiting on a person."]
        sentences = [
            (
                f"Open gate ({gate['kind']}): it spends money or opts into deployment, so only "
                f"the person on the host can answer it, with `{gate['host_command']}`"
                f"{HubDigest._host_note(gate)}."
                if gate["host_command"]
                else (
                    f"Open gate ({gate['kind']}): the person can answer it here, with "
                    f"vibey_answer_gate on gate {gate['gate_id']}."
                )
            )
            for gate in listed[: HubDigest.SPOKEN_GATE_LIMIT]
        ]
        unsaid = total - len(sentences)
        if unsaid:
            sentences.append(f"{unsaid} more gate(s) are open; list them with the gates tool.")
        return sentences

    @staticmethod
    def _host_note(gate: Mapping[str, object]) -> str:
        """What the host command alone does not say, for the two host-only gates whose answer
        is easy to misread. Said inside the gate's own sentence, so the digest stays short."""
        if gate["kind"] == HubDigest._BUDGET_KIND:
            return (
                "; that answer covers the one parked job only, so the person also raises the "
                "project's cap on the host with `vibey budget set --max-cycle-dollars <amount>`"
            )
        options = gate["options"]
        if isinstance(options, list) and set(options) == set(
            HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS
        ):
            return (
                " followed by `--choice local_only` to stay local or `--choice deploy` to "
                "deploy; the choice is theirs"
            )
        return ""

    def _event(self, event: DigestEvent) -> dict[str, object]:
        known = self._event_kind(event.kind)
        what = (
            HubDigest.NOTABLE_EVENTS.get(known, "something notable happened")
            if known is not None
            else "something notable happened"
        )
        if event.detail in HubDigest._PHASE_WORDS:
            what = f"{what}, now in {event.detail}"
        return {"at": self._clean(event.at, 40), "what": what}

    @staticmethod
    def _event_kind(stored: str) -> EventKind | None:
        try:
            return EventKind(stored)
        except ValueError:
            return None

    def _gate(self, gate: DigestGate) -> dict[str, object]:
        host_only = gate.kind in HubScopeSupport.SPEND_GATE_KINDS or set(gate.options) == set(
            HubScopeSupport.DEPLOYMENT_OPT_IN_OPTIONS
        )
        return {
            "gate_id": self._clean(gate.gate_id, 36),
            "kind": self._kind(gate.kind),
            "prompt": self._clean(gate.prompt, HubDigest.MAX_PROMPT_CHARS),
            "options": [self._clean(option, HubDigest.MAX_OPTION_CHARS) for option in gate.options][
                : HubDigest.MAX_OPTIONS
            ],
            "answerable_here": not host_only,
            "host_command": f"vibey answer {self._clean(gate.gate_id, 36)}" if host_only else None,
        }

    @staticmethod
    def _clean(text: str, limit: int) -> str:
        """Control characters out, runs of whitespace to one space, capped at `limit`."""
        plain = " ".join(HubDigest._SHIELD.sanitize_text(text).split())
        return plain if len(plain) <= limit else plain[: limit - 1] + "…"

    @staticmethod
    def _kind(text: str) -> str:
        """A kind or phase name as stored: lowercase letters, digits and underscores, or
        `unknown` when it is anything else, so a hostile name never reaches a sentence."""
        return text if HubDigest._KIND_RE.fullmatch(text) else "unknown"

    @classmethod
    @functools.cache
    def hub_digest(cls) -> HubDigest:
        return HubDigest()

    """The default stateless digest composer."""
