# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The publication policy: what of a ledger a public shard may carry.

Sub-doctrine 7.a says anyone, no matter who, can search the ledger. The ledger was
not written for the public: it holds seed prompts, model output, tool calls, local
paths and whatever an engine read from the web. So the public never reads the ledger
itself. It reads a projection of it, made at read time by this policy, and the
policy is **default-deny**:

- **An event is published only if its kind is allowlisted.** Every other kind is
  withheld whole. The allowlist (`DEFAULT_ALLOWLIST`) names, per kind, the payload
  fields a published record keeps; every other field is withheld.
- **Engine chatter is withheld whole**, whatever the allowlist says: the turn
  traffic between vibey and an engine (`TurnRequested`, `TurnCompleted`) and every
  tool call (`ToolInvoked`), which is where prompts, model output and tool bodies
  land (`infrastructure/engines/loop_events.py` maps each loop's chatter onto
  exactly these kinds).
- **Untrusted provenance is withheld whole.** An event vibey marked `untrusted`
  carries text from outside -- a web page, an issue body -- and publishing it would
  re-serve a stranger's words under this project's name.
- **Every string a published record keeps is scrubbed**: absolute paths (POSIX,
  home-relative, Windows, UNC and `file:` URLs) and email addresses become tokens.
  A key inside a kept value that is itself a path or an address is withheld with
  its value.
- **`repo_path` is never published**, whatever the allowlist says, and a rule set
  that tries to allow it is refused on construction.
- **`_redactions` is published**, for every allowlisted kind, without the kind having to
  name it (operator ruling, 2026-10-24, #668 item 11, #1723): the record of what was
  redacted, as a path and a class and nothing else, so that anyone reading the export can
  tell that a field was redacted, where and why, rather than seeing a bare `[REDACTED]`.
  See `PublicationPolicy._publish_redactions` for what a published entry is. A rule set
  that does not want it says so with `publish_redactions=False`; that is a decision, not
  a default.
- **Credential redaction runs last**, through `CredentialRedactorInterface`, so
  the credential patterns stay in `infrastructure/ledger/redact.py` alone.

Nothing is dropped silently. Every event withheld is counted by reason, every
field withheld and every path, address and credential replaced is counted, per
record and in total, and those counts travel with the shard into the published
site.

**A published record's digest is the digest of what was published.** It is
recomputed after the policy, so a reader can check every record against its own
digest, and a withheld field cannot be recovered by guessing it and hashing. A
record the policy did not change has the same digest it has in the ledger.
"""

import dataclasses
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from hashlib import sha256
from operator import attrgetter
from types import MappingProxyType
from typing import Final, cast
from uuid import UUID

from vibey.domain.engine.errors import VibeyError
from vibey.domain.engine.interfaces.publication_policy_interface import (
    CredentialRedactorInterface,
    PublicationPolicyInterface,
    PublicationRulesInterface,
    TrimCountsInterface,
)
from vibey.domain.engine.ledger import (
    EventKind,
    LedgerEvent,
    Provenance,
    canonical_bytes,
    digest_event,
)
from vibey.domain.engine.private_details import EMAIL_PATTERN

PUBLICATION_SCHEME: Final = "vibey-publication-policy/v1"
"""The policy family a rule set belongs to. Folded into the rules' fingerprint."""

NEVER_PUBLISHED_FIELDS: Final = frozenset({"repo_path"})
"""Field names no rule set may publish. `repo_path` is where the project lives on
the operator's machine: it names a user and a disk layout and means nothing to
anyone else."""

DEFAULT_PATH_TOKEN: Final = "[path]"
DEFAULT_EMAIL_TOKEN: Final = "[email]"
DEFAULT_PRIVATE_SEGMENT_TOKEN: Final = "[private]"
"""What a private segment of a published `_redactions` path becomes. Not `~private~`: a
`~` in an RFC 6901 pointer starts an escape (`~0`, `~1`), so a token holding one is not a
valid segment."""

REDACTIONS_FIELD: Final = "_redactions"
"""The payload field `PayloadRedactor` records what it redacted in: a list of entries,
each a JSON Pointer `path` and a `class`."""

PRIVATE_DETAIL_KEY_CLASS: Final = "private-detail-key"
"""The class whose key *is* the private detail: a payload keyed by an address or a phone
number is redacted because of its key, so the last segment of its path is the value."""

_REDACTION_CLASS: Final = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
"""What a class looks like. An entry whose class is anything else could carry a value in
that field, so it is withheld rather than published."""

ENGINE_CHATTER: Final = frozenset(
    {EventKind.TURN_REQUESTED, EventKind.TURN_COMPLETED, EventKind.TOOL_INVOKED}
)
"""Where every loop's prompts, model output and tool calls land."""

DEFAULT_WITHHELD_PROVENANCE: Final = frozenset({Provenance.UNTRUSTED})

DEFAULT_ALLOWLIST: Final[Mapping[EventKind, frozenset[str]]] = MappingProxyType(
    {
        EventKind.PHASE_TRANSITIONED: frozenset({"from", "to", "cycle", "guard"}),
        EventKind.DECISION_RECORDED: frozenset(
            {
                "decision_id",
                "decision",
                "title",
                "choice",
                "rationale",
                "alternatives",
                "supersedes",
                "next_phase",
                "work_item_id",
                "independent_review",
            }
        ),
        EventKind.QUESTION_ASKED: frozenset(
            {"item_id", "question_id", "text", "default", "blocking", "stage", "cycle"}
        ),
        EventKind.STAGE_SETTLED: frozenset({"stage", "cycle"}),
        EventKind.ANSWER_GIVEN: frozenset({"item_id", "question_id", "answer"}),
        EventKind.ASSUMPTION_STATED: frozenset({"item_id", "assumption_id", "text", "question"}),
        EventKind.FINDING_RAISED: frozenset(
            {"finding_id", "severity", "ambiguity", "text", "automated"}
        ),
        EventKind.FINDING_RESOLVED: frozenset({"finding_id", "resolution"}),
        EventKind.ARTIFACT_PRODUCED: frozenset({"artifact_id", "artifact_type", "title", "cycle"}),
        # That a topic went unresearched is part of the record of what was decided; the
        # reason is left out, since it can name a directory on the operator's machine.
        EventKind.RESEARCH_GAP_RECORDED: frozenset({"topic", "cycle"}),
        EventKind.VERDICT_RENDERED: frozenset({"complete", "success", "remaining_work"}),
        EventKind.VISUAL_DESIGN_OPTED_IN: frozenset({"choice"}),
        EventKind.VISUAL_DESIGN_DECLINED: frozenset({"choice"}),
        EventKind.VISUAL_DESIGN_ACCEPTED: frozenset({"choice"}),
        EventKind.VISUAL_DESIGN_WAIVED: frozenset({"choice"}),
        EventKind.DEPLOYMENT_OPTED_IN: frozenset({"choice"}),
        EventKind.DEPLOYMENT_DECLINED: frozenset({"choice"}),
        # That a project was published, and how, is part of the record; the URL and branch are
        # left out because a private repository's address is the operator's to share.
        EventKind.PUBLISH_COMPLETED: frozenset({"kind", "draft", "visibility"}),
        EventKind.PUBLISH_SKIPPED: frozenset({"reason"}),
        EventKind.DELIVERY_ESTIMATE_RECORDED: frozenset(
            {
                "schema",
                "recorded_at",
                "source_fingerprint",
                "history",
                "time",
                "billing",
                "materials",
                "track_record",
                "assumptions",
                "problems",
            }
        ),
    }
)
"""The default allowlist: the record of what was decided, asked, answered, assumed,
found and resolved, and how the phases moved -- and nothing an engine said on the
way. Kinds absent here are withheld whole; `WITHHELD_KINDS` names every one of them.
Paths an artifact was written to, research content and raw spend are left out on
purpose; the forecast is allowlisted because it is an explicitly derived, human-facing
summary with its assumptions beside it."""

WITHHELD_KINDS: Final[frozenset[EventKind]] = frozenset(
    {
        # What an engine was told and what it wrote: seed prompts, turn text, diffs.
        EventKind.SESSION_SEEDED,
        EventKind.TRANSCRIPT_RECORDED,
        EventKind.FILE_EDITED,
        # The operator's provider accounts, repository and engine rotation.
        EventKind.CAPACITY_REJECTED,
        EventKind.SAVEPOINT_CREATED,
        EventKind.HANDOFF_INITIATED,
        EventKind.HANDOFF_ACCEPTED,
        # Money: raw spend, and the caps the operator sets on it with the account that
        # set them (`vibey budget`). Only the explicit billing projection below reads
        # spend, and it reads no caps.
        EventKind.BUDGET_SPENT,
        EventKind.BUDGET_CAP_CHANGED,
        # ULTRA's operator controls and no-cap declarations name the account and device.
        EventKind.ULTRA_STARTED,
        EventKind.ULTRA_STOPPED,
        EventKind.ULTRA_PASS_COMPLETED,
        EventKind.ULTRA_NO_CAP_CHANGED,
        # Failover and handback name the operator's engines, accounts and probes.
        EventKind.ENGINE_FAILED_OVER,
        EventKind.ENGINE_PROBED,
        EventKind.ENGINE_HANDED_BACK,
        # Hybrid dispatch names the operator's engines, their slots and the paid cap.
        EventKind.ENGINE_SLOT_WAIT_STARTED,
        EventKind.ENGINE_OVERFLOW_SELECTED,
        EventKind.ENGINE_DISPATCH_MEASURED,
        # Who answered a gate, from which account, and what they answered: the answer
        # can carry anything a person typed, and the account is the operator's.
        EventKind.GATE_ANSWERED,
        # A reviewer's decision about a generated asset, or about the whole visual direction,
        # carries the feedback they typed, which can say anything.
        EventKind.VISUAL_ASSET_DECIDED,
        EventKind.VISUAL_DIRECTION_REJECTED,
        # Who closed a gate by abandoning its project, and from which account.
        EventKind.GATE_WITHDRAWN,
        # Whether, and over which of the operator's channels, a person was told a gate
        # was waiting: webhook outcomes describe the operator's own endpoints.
        EventKind.GATE_NOTIFIED,
        EventKind.GATE_NOTICE_UNDELIVERABLE,
        # A failure's detail quotes whatever the handler raised -- tool and model output
        # included.
        EventKind.JOB_FAILED,
        # Which devices could reach the hub, and which scopes the host granted them.
        EventKind.HUB_DEVICE_PAIRED,
        EventKind.HUB_DEVICE_REVOKED,
        # Queue operations: who reordered which job, and what the reaper did.
        EventKind.JOB_PRIORITY_BUMPED,
        EventKind.JOB_PRIORITY_UNBUMPED,
        EventKind.JOB_PRIORITY_REFUSED,
        EventKind.QUEUE_REAPED,
        # Who used the hub's web search and fetch, and which hosts a fetch reached: the
        # operator's own record of what left the computer.
        EventKind.WEB_SEARCHED,
        EventKind.WEB_FETCHED,
        # The snapshot a run was given: digests and counts, but of the operator's own
        # plugins and MCP server configuration.
        EventKind.LOOP_CAPABILITIES_SNAPSHOTTED,
        # The residency bounds a tuning pass settled on: derived from how long the operator's
        # own hardware took to load and run a model.
        EventKind.RESIDENCY_TUNED,
        # Which engine, seat and model a job was routed to, and which adapters the pool
        # refused and why: the operator's own fleet and hardware.
        EventKind.LOOP_ROUTED,
        EventKind.PAID_FALLBACK_DECLARED,
        # A lane's read concurrency, tuned from the latency of the operator's own services.
        EventKind.LANE_CAPACITY_CHANGED,
        # An iteration's distance to done and which way it moved: the operator's own work.
        EventKind.TRAJECTORY_RECORDED,
    }
)
"""Every kind the default rules withhold whole, named so that none is withheld -- or
published -- by omission. The policy is default-deny whatever this set says; it is the
record of each decision, and `tests/domain/test_publication_policy.py` fails when a
kind is in none of `DEFAULT_ALLOWLIST`, `ENGINE_CHATTER` and this set, or in two."""

# A path starts where a word could: at the start of the text, or after whitespace, a
# quote, an opening `(`, `[` or `{`, or one of `=,;:|>`. Not after a letter, a digit, a
# slash or `<`, so `a/b`, the path of `https://host/a/b` and the `/p` of `</p>` are left
# alone. The class is negated so the lookbehind stays one character wide.
_BOUNDARY: Final = r"(?<![^\s'\"`(\[{=,;:|>])"
_SEGMENT: Final = r"[^\s/'\"`<>(){}|,;]"
_PATH: Final = re.compile(
    "|".join(
        (
            r"(?i:file:)//[^\s'\"`<>]*",
            _BOUNDARY + r"[A-Za-z]:[\\/][^\s'\"`<>|]*",
            _BOUNDARY + r"\\\\[^\s'\"`<>|]+",
            _BOUNDARY + r"~[\w.-]*/" + _SEGMENT + r"*(?:/" + _SEGMENT + r"*)*",
            _BOUNDARY + r"/" + _SEGMENT + r"+(?:/" + _SEGMENT + r"+)*/?",
        )
    )
)
# local@domain with a dotted domain ending in letters, so `vibey@1.1.0` and
# `name@localhost` survive and `adam@example.com` does not.
_EMAIL: Final = EMAIL_PATTERN


class WithheldReason(StrEnum):
    """Why an event was withheld whole. Checked in this order; the first wins."""

    UNTRUSTED_PROVENANCE = "untrusted_provenance"
    ENGINE_CHATTER = "engine_chatter"
    KIND_NOT_ALLOWLISTED = "kind_not_allowlisted"


class InvalidPublicationRules(VibeyError):
    """A rule set that contradicts a rule no rule set may break.

    An exception type, so it has no interface beside it: a `Protocol` cannot be
    raised or caught, and the seam an error crosses is its type.
    """


@dataclass(frozen=True, slots=True)
class PublicationRules:
    """The data the policy applies, in one place (ADR-0018): widening what is
    published is a change to this value and nothing else."""

    allowed: Mapping[EventKind, frozenset[str]] = field(default_factory=lambda: DEFAULT_ALLOWLIST)
    chatter: frozenset[EventKind] = ENGINE_CHATTER
    withheld_provenance: frozenset[Provenance] = DEFAULT_WITHHELD_PROVENANCE
    path_token: str = DEFAULT_PATH_TOKEN
    email_token: str = DEFAULT_EMAIL_TOKEN
    private_segment_token: str = DEFAULT_PRIVATE_SEGMENT_TOKEN
    publish_redactions: bool = True
    scheme: str = PUBLICATION_SCHEME

    def __post_init__(self) -> None:
        for kind, names in self.allowed.items():
            refused = names & NEVER_PUBLISHED_FIELDS
            if refused:
                raise InvalidPublicationRules(
                    f"{kind.value} may not publish {', '.join(sorted(refused))}: "
                    "that field is never published"
                )
        # A copy the caller cannot mutate after the check.
        object.__setattr__(self, "allowed", MappingProxyType(dict(self.allowed)))

    @property
    def never_published(self) -> frozenset[str]:
        return NEVER_PUBLISHED_FIELDS

    @property
    def fingerprint(self) -> str:
        return sha256(
            canonical_bytes(
                {
                    "scheme": self.scheme,
                    "allowed": {kind.value: sorted(names) for kind, names in self.allowed.items()},
                    "chatter": sorted(kind.value for kind in self.chatter),
                    "withheld_provenance": sorted(p.value for p in self.withheld_provenance),
                    "never_published": sorted(NEVER_PUBLISHED_FIELDS),
                    "path_token": self.path_token,
                    "email_token": self.email_token,
                    "private_segment_token": self.private_segment_token,
                    "publish_redactions": self.publish_redactions,
                }
            )
        ).hexdigest()


@dataclass(frozen=True, slots=True)
class TrimCounts:
    """What the policy removed from inside published records."""

    fields: int = 0
    paths: int = 0
    emails: int = 0
    credentials: int = 0

    @property
    def total(self) -> int:
        return self.fields + self.paths + self.emails + self.credentials

    def plus(self, other: TrimCountsInterface) -> "TrimCounts":
        return TrimCounts(
            fields=self.fields + other.fields,
            paths=self.paths + other.paths,
            emails=self.emails + other.emails,
            credentials=self.credentials + other.credentials,
        )


NO_TRIM: Final = TrimCounts()


@dataclass(frozen=True, slots=True)
class PublicationDecision:
    """What the policy did with one event."""

    record: LedgerEvent | None
    withheld: WithheldReason | None
    trim: TrimCountsInterface = NO_TRIM


@dataclass(frozen=True, slots=True)
class PublicationOutcome:
    """What the policy did with a ledger."""

    records: tuple[LedgerEvent, ...]
    trims: Mapping[UUID, TrimCountsInterface]
    withheld: Mapping[WithheldReason, int]
    trimmed: TrimCountsInterface

    @property
    def events_withheld(self) -> int:
        return sum(self.withheld.values())


class PublicationPolicy:
    """Projects ledger events onto what a public shard may carry. Pure."""

    def __init__(
        self,
        rules: PublicationRulesInterface | None = None,
        *,
        redactor: CredentialRedactorInterface | None = None,
    ) -> None:
        self._rules: PublicationRulesInterface = rules if rules is not None else DEFAULT_RULES
        self._redactor = redactor

    @property
    def rules(self) -> PublicationRulesInterface:
        return self._rules

    def decide(self, event: LedgerEvent) -> PublicationDecision:
        reason = self._reason(event)
        if reason is not None:
            return PublicationDecision(record=None, withheld=reason)
        record, trim = self._publish(event)
        return PublicationDecision(record=record, withheld=None, trim=trim)

    def apply(self, events: Sequence[LedgerEvent]) -> PublicationOutcome:
        withheld = dict.fromkeys(WithheldReason, 0)
        records: list[LedgerEvent] = []
        trims: dict[UUID, TrimCountsInterface] = {}
        trimmed: TrimCountsInterface = NO_TRIM
        for event in sorted(events, key=attrgetter("seq")):
            reason = self._reason(event)
            if reason is not None:
                withheld[reason] += 1
                continue
            record, trim = self._publish(event)
            records.append(record)
            if trim.total:
                trims[record.event_id] = trim
                trimmed = trimmed.plus(trim)
        return PublicationOutcome(
            records=tuple(records),
            trims=MappingProxyType(trims),
            withheld=MappingProxyType(withheld),
            trimmed=trimmed,
        )

    def _publish(self, event: LedgerEvent) -> tuple[LedgerEvent, TrimCountsInterface]:
        # `_reason` withholds every unrecognized kind before `_publish` is called.
        # The cast records that invariant without importing a newer kind's meaning.
        kind = cast(EventKind, event.kind)
        keep = self._rules.allowed[kind] - self._rules.never_published
        payload: dict[str, object] = {}
        trim: TrimCountsInterface = NO_TRIM
        for key, value in event.payload.items():
            if key == REDACTIONS_FIELD and self._rules.publish_redactions:
                entries, inner = self._publish_redactions(value)
                if entries:
                    payload[key] = entries
                trim = trim.plus(inner)
                continue
            if key not in keep:
                trim = trim.plus(TrimCounts(fields=1))
                continue
            payload[key], inner = self._scrub(value)
            trim = trim.plus(inner)
        if self._redactor is not None:
            redacted = dict(self._redactor.redact(payload))
            if redacted != payload:
                trim = trim.plus(TrimCounts(credentials=1))
            payload = redacted
        return dataclasses.replace(event, payload=payload, digest=digest_event(payload)), trim

    def _publish_redactions(
        self, value: object
    ) -> tuple[list[dict[str, str]], TrimCountsInterface]:
        """A payload's `_redactions`, as `{"path", "class"}` entries and nothing else.

        The design question #1723 had to settle: the recorded path is built from the
        redacted key's name, and for `private-detail-key` the key is the private detail,
        so copying the path through would publish what was redacted. A private segment is
        therefore replaced by `private_segment_token` and the class kept, so a reader
        learns that something private sat at that depth and not what. A segment is
        private when it is the last of a `private-detail-key` entry, or is itself an
        address or a path (the keys `_scrub_mapping` withholds from a published record).

        Nothing else of an entry survives: a field other than `path` and `class` (a value,
        a hash or a length of one) is dropped and counted, and an entry that is not a
        pointer and a class of the usual shape is withheld whole and counted. Each
        replaced segment is counted as a replaced path. An empty or absent record
        publishes nothing: no field, not an empty one.
        """
        if not isinstance(value, list | tuple):
            return [], TrimCounts(fields=1)
        entries: list[dict[str, str]] = []
        trim: TrimCountsInterface = NO_TRIM
        for item in value:
            published, inner = self._publish_redaction(item)
            trim = trim.plus(inner)
            if published is not None:
                entries.append(published)
        return entries, trim

    def _publish_redaction(self, item: object) -> tuple[dict[str, str] | None, TrimCountsInterface]:
        if isinstance(item, Mapping):
            path, kind = item.get("path"), item.get("class")
            extra = sum(1 for key in item if key not in ("path", "class"))
        elif isinstance(item, list | tuple) and len(item) == 2:
            (path, kind), extra = item, 0
        else:
            return None, TrimCounts(fields=1)
        if (
            not isinstance(path, str)
            or not (path == "" or path.startswith("/"))
            or not isinstance(kind, str)
            or not _REDACTION_CLASS.fullmatch(kind)
        ):
            return None, TrimCounts(fields=1)
        segments = [part for part in path.split("/")[1:]] if path else []
        replaced = 0
        for index, segment in enumerate(segments):
            name = segment.replace("~1", "/").replace("~0", "~")
            last_private = kind == PRIVATE_DETAIL_KEY_CLASS and index == len(segments) - 1
            if last_private or _EMAIL.search(name) or _PATH.search(name):
                segments[index] = self._rules.private_segment_token
                replaced += 1
        shown = "".join(f"/{segment}" for segment in segments)
        return {"path": shown, "class": kind}, TrimCounts(fields=extra, paths=replaced)

    def _reason(self, event: LedgerEvent) -> WithheldReason | None:
        if event.provenance in self._rules.withheld_provenance:
            return WithheldReason.UNTRUSTED_PROVENANCE
        if event.kind in self._rules.chatter:
            return WithheldReason.ENGINE_CHATTER
        if event.kind not in self._rules.allowed:
            return WithheldReason.KIND_NOT_ALLOWLISTED
        return None

    def _scrub(self, value: object) -> tuple[object, TrimCountsInterface]:
        if value is None or isinstance(value, bool | int | float):
            return value, NO_TRIM
        if isinstance(value, str):
            text, emails = _EMAIL.subn(self._rules.email_token, value)
            text, paths = _PATH.subn(self._rules.path_token, text)
            return text, TrimCounts(paths=paths, emails=emails)
        if isinstance(value, Mapping):
            return self._scrub_mapping(value)
        if isinstance(value, list | tuple):
            items: list[object] = []
            trim: TrimCountsInterface = NO_TRIM
            for item in value:
                clean, inner = self._scrub(item)
                items.append(clean)
                trim = trim.plus(inner)
            return items, trim
        # Payloads decoded from JSON never get here; anything else is published as
        # the text `canonical_bytes` would hash it as, and scrubbed like any text.
        return self._scrub(str(value))

    def _scrub_mapping(self, value: Mapping[object, object]) -> tuple[object, TrimCountsInterface]:
        kept: dict[str, object] = {}
        trim: TrimCountsInterface = NO_TRIM
        for key, item in value.items():
            name = str(key)
            if _EMAIL.search(name) or _PATH.search(name):
                # A key is a name, not content: one that is a path or an address
                # is withheld with its value rather than rewritten into a token
                # that two keys could collide on.
                trim = trim.plus(TrimCounts(fields=1))
                continue
            kept[name], inner = self._scrub(item)
            trim = trim.plus(inner)
        return kept, trim


DEFAULT_RULES: Final[PublicationRulesInterface] = PublicationRules()
"""The default-deny rules. Annotated with the interface so `mypy --strict` checks
the class against its declared seam."""

DEFAULT_POLICY: Final[PublicationPolicyInterface] = PublicationPolicy()
"""The default rules with no credential redactor. A caller that publishes passes one
(`vibey ledger export` passes `infrastructure/ledger/redact.py`'s)."""

# An operator-scoped billing shard is deliberately a different projection from the
# public shard above. Public export withholds raw spend; this explicit opt-in keeps only
# the numeric fields and event kinds the budget brake and phase-timing projection consume,
# so ``vibey-gh forecast`` can use real billing history without publishing prompts,
# outputs, tool bodies or credentials. Empty payload allowlists are intentional: the
# event kind itself is the operational count.
BILLING_ALLOWLIST: Final[Mapping[EventKind, frozenset[str]]] = MappingProxyType(
    {
        EventKind.TURN_COMPLETED: frozenset({"cost_usd"}),
        EventKind.BUDGET_SPENT: frozenset({"dollars", "turns"}),
        EventKind.PHASE_TRANSITIONED: frozenset(),
        EventKind.CAPACITY_REJECTED: frozenset(),
        EventKind.HANDOFF_INITIATED: frozenset(),
        EventKind.TOOL_INVOKED: frozenset(),
        EventKind.FILE_EDITED: frozenset(),
        EventKind.ARTIFACT_PRODUCED: frozenset(),
    }
)
# The billing projection does not keep `_redactions`: it publishes cost, not payloads, so
# there is nothing in it for a record of redactions to describe (#1723). A `_redactions`
# field in a payload it sees is withheld and counted like any other field it does not name.
BILLING_RULES: Final[PublicationRulesInterface] = PublicationRules(
    allowed=BILLING_ALLOWLIST,
    chatter=frozenset(),
    publish_redactions=False,
    scheme="vibey-billing-publication/v1",
)
BILLING_POLICY: Final[PublicationPolicyInterface] = PublicationPolicy(BILLING_RULES)
"""The explicit operator-only billing projection consumed by the forecast."""
