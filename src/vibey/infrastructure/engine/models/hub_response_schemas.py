# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from typing import Any, ClassVar


class HubResponseSchemas:
    """The JSON Schema of every success body the hub returns: the keys a client may rely on.

    Data only. `NAMED` names each for the document's components. Each object names its stable keys as `required` and leaves
    `additionalProperties` open, so a new key never breaks a client. `HubAppFactory`
    declares them on the routes, `vibey serve --openapi` publishes them in
    `docs/reference/hub-api.json`, and `tests/infrastructure/hub/test_hub_contract.py`
    holds every route to them."""

    LIVE: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {"status": {"type": "string"}},
        "required": ["status"],
    }

    METRICS: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {"latency": {"type": "object"}, "alert_counters": {"type": "object"}},
        "required": ["alert_counters", "latency"],
    }

    PROJECTS: ClassVar[dict[str, Any]] = {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "project_id": {"type": "string"},
                "name": {"type": "string"},
                "phase": {"type": "string"},
                "cycle": {"type": "integer"},
                "max_cycles": {"type": "integer"},
                "repo_path": {"type": "string"},
                "created_at": {"type": "string"},
                "open_gates": {"type": "integer"},
            },
            "required": [
                "created_at",
                "cycle",
                "max_cycles",
                "name",
                "open_gates",
                "phase",
                "project_id",
                "repo_path",
            ],
        },
    }

    STATUS: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "project_id": {"type": "string"},
            "name": {"type": "string"},
            "phase": {"type": "string"},
            "cycle": {"type": "integer"},
            "max_cycles": {"type": "integer"},
            "repo_path": {"type": "string"},
            "visual_decision": {"type": ["string", "null"]},
            "deployment_decision": {"type": ["string", "null"]},
            "queue_depth": {"type": "object", "additionalProperties": {"type": "integer"}},
            "circuits": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "engine_id": {"type": "string"},
                        "installed": {"type": "boolean"},
                        "version": {"type": ["string", "null"]},
                        "conformance_ok": {"type": "boolean"},
                        "circuit": {"type": "string"},
                        "capacity_state": {"type": ["string", "null"]},
                        "consecutive_fail": {"type": "integer"},
                        "cost_usd_cycle": {"type": "number"},
                        "selected_count": {"type": "integer"},
                    },
                    "required": [
                        "capacity_state",
                        "circuit",
                        "conformance_ok",
                        "consecutive_fail",
                        "cost_usd_cycle",
                        "engine_id",
                        "installed",
                        "selected_count",
                        "version",
                    ],
                },
            },
            "active_worktrees": {"type": "array", "items": {"type": "string"}},
            "integration_branch": {"type": "string"},
        },
        "required": [
            "active_worktrees",
            "circuits",
            "cycle",
            "deployment_decision",
            "integration_branch",
            "max_cycles",
            "name",
            "phase",
            "project_id",
            "queue_depth",
            "repo_path",
            "visual_decision",
        ],
    }

    DIGEST: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "project": {
                "type": ["object", "null"],
                "properties": {
                    "project_id": {"type": "string"},
                    "name": {"type": "string"},
                    "phase": {"type": "string"},
                    "cycle": {"type": "integer"},
                    "max_cycles": {"type": "integer"},
                },
            },
            "work": {
                "type": "object",
                "properties": {
                    "running": {"type": "integer"},
                    "queued": {"type": "integer"},
                    "waiting": {"type": "integer"},
                    "running_kinds": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["queued", "running", "running_kinds", "waiting"],
            },
            "recent": {"type": "array", "items": {"type": "object"}},
            "open_gates": {"type": "integer"},
            "gates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "gate_id": {"type": "string"},
                        "kind": {"type": "string"},
                        "prompt": {"type": "string"},
                        "options": {"type": "array", "items": {"type": "string"}},
                        "answerable_here": {"type": "boolean"},
                        "host_command": {"type": ["string", "null"]},
                    },
                    "required": [
                        "answerable_here",
                        "gate_id",
                        "host_command",
                        "kind",
                        "options",
                        "prompt",
                    ],
                },
            },
            "text": {"type": "string"},
        },
        "required": ["gates", "open_gates", "project", "recent", "text", "work"],
    }

    GATES: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "gates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "gate_id": {"type": "string"},
                        "project_id": {"type": "string"},
                        "project_name": {"type": "string"},
                        "job_id": {"type": ["string", "null"]},
                        "kind": {"type": "string"},
                        "prompt": {"type": "string"},
                        "options": {"type": "array", "items": {"type": "string"}},
                        "default_answer": {},
                        "raised_at": {"type": "string"},
                        "timeout_at": {"type": ["string", "null"]},
                        "answer_with": {"type": "string"},
                    },
                    "required": [
                        "answer_with",
                        "default_answer",
                        "gate_id",
                        "job_id",
                        "kind",
                        "options",
                        "project_id",
                        "project_name",
                        "prompt",
                        "raised_at",
                        "timeout_at",
                    ],
                },
            }
        },
        "required": ["gates"],
    }

    ANSWERED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "gate_id": {"type": "string"},
            "project_id": {"type": "string"},
            "kind": {"type": "string"},
            "answer": {"type": ["object", "null"]},
            "answered_by": {"type": ["string", "null"]},
            "answered_at": {"type": ["string", "null"]},
            "request_id": {"type": ["string", "null"]},
            "replayed": {"type": "boolean"},
        },
        "required": [
            "answer",
            "answered_at",
            "answered_by",
            "gate_id",
            "kind",
            "project_id",
            "replayed",
            "request_id",
        ],
    }

    BUDGET: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "project_id": {"type": "string"},
            "name": {"type": "string"},
            "cycle": {"type": "integer"},
            "caps": {
                "type": "object",
                "properties": {
                    "max_cycle_dollars": {"type": ["number", "null"]},
                    "max_cycle_turns": {"type": ["integer", "null"]},
                },
                "required": ["max_cycle_dollars", "max_cycle_turns"],
            },
            "spend": {
                "type": "object",
                "properties": {"dollars": {"type": "number"}, "turns": {"type": "integer"}},
                "required": ["dollars", "turns"],
            },
            "exhausted": {"type": "boolean"},
            "history": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "at": {"type": "string"},
                        "by": {"type": ["string", "null"]},
                        "field": {"type": "string"},
                        "old": {"type": ["number", "null"]},
                        "new": {"type": ["number", "null"]},
                    },
                    "required": ["at", "by", "field", "new", "old"],
                },
            },
        },
        "required": ["caps", "cycle", "exhausted", "history", "name", "project_id", "spend"],
    }

    QUEUE: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "project_id": {"type": "string"},
            "jobs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "position": {"type": ["integer", "null"]},
                        "job_id": {"type": "string"},
                        "state": {"type": "string"},
                        "kind": {"type": "string"},
                        "phase": {"type": "string"},
                        "work_item_id": {"type": ["string", "null"]},
                        "bump_seq": {"type": ["integer", "null"]},
                        "bump_named": {"type": "boolean"},
                        "priority": {"type": "integer"},
                        "run_after": {"type": "string"},
                        "waiting_on": {"type": "array", "items": {"type": "string"}},
                        "claimable_here": {"type": "boolean"},
                    },
                    "required": [
                        "bump_named",
                        "bump_seq",
                        "claimable_here",
                        "job_id",
                        "kind",
                        "phase",
                        "position",
                        "priority",
                        "run_after",
                        "state",
                        "waiting_on",
                        "work_item_id",
                    ],
                },
            },
        },
        "required": ["jobs", "project_id"],
    }

    BUMPED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "action": {"type": "string"},
            "by": {"type": "string"},
            "target": {"type": "string"},
            "changed": {"type": "boolean"},
            "named": {"type": "boolean"},
            "note": {"type": "string"},
            "moved": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "job_id": {"type": "string"},
                        "bump_seq": {"type": ["integer", "null"]},
                        "previous": {"type": ["integer", "null"]},
                    },
                    "required": ["bump_seq", "job_id", "previous"],
                },
            },
            "kept": {"type": "array", "items": {"type": "string"}},
            "swept": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "job_id": {"type": "string"},
                        "bump_seq": {"type": ["integer", "null"]},
                        "previous": {"type": ["integer", "null"]},
                    },
                    "required": ["bump_seq", "job_id", "previous"],
                },
            },
            "skipped": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "action",
            "by",
            "changed",
            "kept",
            "moved",
            "named",
            "note",
            "skipped",
            "swept",
            "target",
        ],
    }

    CREATED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "project_id": {"type": "string"},
            "name": {"type": "string"},
            "outcome": {"type": "string"},
        },
        "required": ["name", "outcome", "project_id"],
    }

    MESSAGE: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {"message": {"type": "string"}},
        "required": ["message"],
    }

    ABANDONED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "project_id": {"type": "string"},
            "name": {"type": "string"},
            "from": {"type": "string"},
            "to": {"type": "string"},
            "cycle": {"type": "integer"},
            "dry_run": {"type": "boolean"},
            "already_abandoned": {"type": "boolean"},
            "written": {"type": "boolean"},
            "reason": {"type": "string"},
            "by": {"type": "string"},
            "account": {"type": "string"},
            "cancelled_jobs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "job_id": {"type": "string"},
                        "kind": {"type": "string"},
                        "state": {"type": "string"},
                    },
                    "required": ["job_id", "kind", "state"],
                },
            },
            "withdrawn_gates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "gate_id": {"type": "string"},
                        "kind": {"type": "string"},
                        "job_id": {"type": ["string", "null"]},
                    },
                    "required": ["gate_id", "job_id", "kind"],
                },
            },
        },
        "required": [
            "account",
            "already_abandoned",
            "by",
            "cancelled_jobs",
            "cycle",
            "dry_run",
            "from",
            "name",
            "project_id",
            "reason",
            "to",
            "withdrawn_gates",
            "written",
        ],
    }

    LEDGER: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "truncated": {"type": "boolean"},
            "events": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "event_id": {"type": "string"},
                        "project_id": {"type": "string"},
                        "seq": {"type": "integer"},
                        "cycle": {"type": "integer"},
                        "phase": {"type": "string"},
                        "kind": {"type": "string"},
                        "engine_id": {"type": ["string", "null"]},
                        "job_id": {"type": ["string", "null"]},
                        "causation_id": {"type": ["string", "null"]},
                        "correlation_id": {"type": "string"},
                        "provenance": {"type": "string"},
                        "produced_at": {"type": "string"},
                        "digest": {"type": "string"},
                        "payload": {"type": "object"},
                    },
                    "required": [
                        "causation_id",
                        "correlation_id",
                        "cycle",
                        "digest",
                        "engine_id",
                        "event_id",
                        "job_id",
                        "kind",
                        "payload",
                        "phase",
                        "produced_at",
                        "project_id",
                        "provenance",
                        "seq",
                    ],
                },
            },
            "project_id": {"type": "string"},
            "scope": {"type": "string"},
        },
        "required": ["events", "truncated"],
    }

    LEDGER_AFTER: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "project_id": {"type": "string"},
            "events": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "event_id": {"type": "string"},
                        "project_id": {"type": "string"},
                        "seq": {"type": "integer"},
                        "cycle": {"type": "integer"},
                        "phase": {"type": "string"},
                        "kind": {"type": "string"},
                        "engine_id": {"type": ["string", "null"]},
                        "job_id": {"type": ["string", "null"]},
                        "causation_id": {"type": ["string", "null"]},
                        "correlation_id": {"type": "string"},
                        "provenance": {"type": "string"},
                        "produced_at": {"type": "string"},
                        "digest": {"type": "string"},
                        "payload": {"type": "object"},
                    },
                    "required": [
                        "causation_id",
                        "correlation_id",
                        "cycle",
                        "digest",
                        "engine_id",
                        "event_id",
                        "job_id",
                        "kind",
                        "payload",
                        "phase",
                        "produced_at",
                        "project_id",
                        "provenance",
                        "seq",
                    ],
                },
            },
            "last_seq": {"type": ["integer", "null"]},
        },
        "required": ["events", "last_seq", "project_id"],
    }

    LOOPS: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "efforts": {"type": "array", "items": {"type": "string"}},
            "default_loop": {"type": "string"},
            "paid_default_engine": {"type": "string"},
            "paid_default": {"type": "string"},
            "ladder": {
                "type": "object",
                "properties": {
                    "phase_base": {"type": "object"},
                    "build_attempts": {"type": "array", "items": {"type": "string"}},
                    "exhausted_after": {"type": "integer"},
                    "rotates_when_effort_rises": {"type": "boolean"},
                },
                "required": [
                    "build_attempts",
                    "exhausted_after",
                    "phase_base",
                    "rotates_when_effort_rises",
                ],
            },
            "loops": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "loop": {"type": "string"},
                        "tier": {"type": "string"},
                        "default": {"type": "boolean"},
                        "declared_only": {"type": "boolean"},
                        "engines": {"type": "array", "items": {"type": "object"}},
                        "by_effort": {"type": "object"},
                    },
                    "required": [
                        "by_effort",
                        "declared_only",
                        "default",
                        "engines",
                        "loop",
                        "tier",
                    ],
                },
            },
        },
        "required": [
            "default_loop",
            "efforts",
            "ladder",
            "loops",
            "paid_default",
            "paid_default_engine",
        ],
    }

    LANES: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "lanes": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string"},
                        "engine": {"type": "string"},
                        "cwd": {"type": "string"},
                        "events_path": {"type": "string"},
                        "label": {"type": "string"},
                        "state": {"type": "string"},
                        "outcome": {"type": ["string", "null"]},
                        "offset": {"type": "integer"},
                        "last_event_at": {"type": "number"},
                    },
                    "required": [
                        "cwd",
                        "engine",
                        "events_path",
                        "id",
                        "label",
                        "last_event_at",
                        "offset",
                        "outcome",
                        "state",
                    ],
                },
            }
        },
        "required": ["lanes"],
    }

    LANE_TAIL: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "events_path": {"type": "string"},
            "from": {"type": "integer"},
            "offset": {"type": "integer"},
            "lines": {"type": "array", "items": {"type": "string"}},
            "truncated": {"type": "boolean"},
        },
        "required": ["events_path", "from", "lines", "offset", "truncated"],
    }

    DOCTOR: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "scope": {"type": "string"},
            "checks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "mark": {"type": "string"},
                        "detail": {"type": "string"},
                    },
                    "required": ["detail", "mark", "name"],
                },
            },
        },
        "required": ["checks", "scope"],
    }

    CHAT: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "reply": {"type": "string"},
            "tool_calls": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "arguments": {"type": "object"},
                        "result": {},
                    },
                    "required": ["arguments", "name"],
                },
            },
            "gates": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "gate_id": {"type": "string"},
                        "project_id": {"type": "string"},
                        "kind": {"type": "string"},
                        "prompt": {"type": "string"},
                        "options": {"type": "array", "items": {"type": "string"}},
                        "default_answer": {},
                        "is_spend": {"type": "boolean"},
                        "requires_scope": {"type": "string"},
                        "grant_key": {"type": ["string", "null"]},
                    },
                    "required": [
                        "default_answer",
                        "gate_id",
                        "grant_key",
                        "is_spend",
                        "kind",
                        "options",
                        "project_id",
                        "prompt",
                        "requires_scope",
                    ],
                },
            },
            "project_id": {"type": ["string", "null"]},
        },
        "required": ["gates", "project_id", "reply", "tool_calls"],
    }

    OFFER: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "code": {"type": "string"},
            "expires_at": {"type": "number"},
            "scopes": {"type": "array", "items": {"type": "string"}},
            "fingerprint": {"type": "string"},
            "uri": {"type": "string"},
        },
        "required": ["code", "expires_at", "fingerprint", "scopes", "uri"],
    }

    CLAIMED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "device_id": {"type": "string"},
            "key": {"type": "string"},
            "scopes": {"type": "array", "items": {"type": "string"}},
            "fingerprint": {"type": "string"},
        },
        "required": ["device_id", "fingerprint", "key", "scopes"],
    }

    DEVICES: ClassVar[dict[str, Any]] = {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "device_id": {"type": "string"},
                "name": {"type": "string"},
                "scopes": {"type": "array", "items": {"type": "string"}},
                "paired_at": {"type": "number"},
            },
            "required": ["device_id", "name", "paired_at", "scopes"],
        },
    }

    REVOKED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {"revoked": {"type": "string"}},
        "required": ["revoked"],
    }

    ACP_CREATED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {"session_id": {"type": "string"}},
        "required": ["session_id"],
    }

    ACP_SESSIONS: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "sessions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "session_id": {"type": "string"},
                        "cwd": {"type": "string"},
                        "title": {"type": ["string", "null"]},
                        "updated_at": {"type": "string"},
                        "closed": {"type": "boolean"},
                    },
                    "required": ["closed", "cwd", "session_id", "title", "updated_at"],
                },
            },
            "next_cursor": {"type": ["string", "null"]},
        },
        "required": ["next_cursor", "sessions"],
    }

    ACP_STORED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {"stored": {"type": "boolean"}},
        "required": ["stored"],
    }

    ACP_SUMMARY: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "session_id": {"type": "string"},
            "newest_seq": {"type": ["integer", "null"]},
            "mode": {"type": ["object", "null"]},
            "attach": {"type": ["object", "null"]},
            "title": {"type": ["object", "null"]},
        },
        "required": ["attach", "mode", "newest_seq", "session_id", "title"],
    }

    ACP_EVENTS: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "events": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "seq": {"type": "integer"},
                        "kind": {"type": "string"},
                        "payload": {"type": "object"},
                    },
                    "required": ["kind", "payload", "seq"],
                },
            },
            "last_seq": {"type": ["integer", "null"]},
        },
        "required": ["events", "last_seq"],
    }

    INPUT: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "digest": {"type": "string"},
            "kind": {"type": "string"},
            "name": {"type": "string"},
            "size": {"type": "integer"},
        },
        "required": ["digest", "kind", "name", "size"],
    }

    INPUTS: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "project_id": {"type": "string"},
            "inputs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "digest": {"type": "string"},
                        "kind": {"type": "string"},
                        "name": {"type": "string"},
                        "size": {"type": "integer"},
                    },
                    "required": ["digest", "kind", "name", "size"],
                },
            },
            "skipped": {},
        },
        "required": ["inputs", "project_id", "skipped"],
    }

    SEARCHED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "untrusted": {"type": "boolean"},
            "framing": {"type": "string"},
            "audited": {"type": "boolean"},
            "backend": {"type": "string"},
            "notice": {"type": ["string", "null"]},
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "url": {"type": "string"},
                        "snippet": {"type": "string"},
                    },
                    "required": ["snippet", "title", "url"],
                },
            },
        },
        "required": ["audited", "backend", "framing", "notice", "results", "untrusted"],
    }

    FETCHED: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "untrusted": {"type": "boolean"},
            "framing": {"type": "string"},
            "audited": {"type": "boolean"},
            "url": {"type": "string"},
            "hosts": {"type": "array", "items": {"type": "string"}},
            "content_type": {"type": "string"},
            "truncated": {"type": "boolean"},
            "text": {"type": "string"},
        },
        "required": [
            "audited",
            "content_type",
            "framing",
            "hosts",
            "text",
            "truncated",
            "untrusted",
            "url",
        ],
    }

    RUN: ClassVar[dict[str, Any]] = {
        "type": "object",
        "properties": {
            "request_id": {"type": "string"},
            "state": {"type": "string"},
            "url": {"type": "string"},
            "exit_code": {"type": ["integer", "null"]},
            "stdout": {"type": "string"},
            "stderr": {"type": "string"},
            "detail": {"type": "string"},
        },
        "required": ["detail", "exit_code", "request_id", "state", "stderr", "stdout", "url"],
    }

    NAMED: ClassVar[dict[str, dict[str, Any]]] = {
        "Health": LIVE,
        "Metrics": METRICS,
        "ProjectList": PROJECTS,
        "ProjectStatus": STATUS,
        "Digest": DIGEST,
        "GateList": GATES,
        "GateAnswer": ANSWERED,
        "Budget": BUDGET,
        "Queue": QUEUE,
        "Bump": BUMPED,
        "CreatedProject": CREATED,
        "Message": MESSAGE,
        "Abandonment": ABANDONED,
        "LedgerSearch": LEDGER,
        "LedgerPage": LEDGER_AFTER,
        "Loops": LOOPS,
        "LaneList": LANES,
        "LaneTail": LANE_TAIL,
        "DoctorReport": DOCTOR,
        "ChatReply": CHAT,
        "PairingOffer": OFFER,
        "PairingClaim": CLAIMED,
        "DeviceList": DEVICES,
        "RevokedDevice": REVOKED,
        "AcpSessionCreated": ACP_CREATED,
        "AcpSessionList": ACP_SESSIONS,
        "AcpEventStored": ACP_STORED,
        "AcpSession": ACP_SUMMARY,
        "AcpEventList": ACP_EVENTS,
        "RunInput": INPUT,
        "RunInputList": INPUTS,
        "WebSearchResults": SEARCHED,
        "WebPage": FETCHED,
        "WorkflowRun": RUN,
    }
    """Each shape above under the name it has in the document's `components.schemas`: the type
    name a generated client gets. Renaming one breaks that client."""
