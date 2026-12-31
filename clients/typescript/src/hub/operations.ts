import type { operations } from "../generated/hub-api.js";

export interface Operation {
  readonly method: "GET" | "POST";
  readonly path: string;
}

export type CoveredOperation = keyof typeof Operations.covered;

/** Every hub operation is in `covered` or in `excluded`; a test reads the contract to hold it. */
export class Operations {
  static readonly covered = {
    health_live: { method: "GET", path: "/health/live" },
    health_ready: { method: "GET", path: "/health/ready" },
    list_projects: { method: "GET", path: "/api/v1/projects" },
    create_project: { method: "POST", path: "/api/v1/projects" },
    get_project_status: { method: "GET", path: "/api/v1/projects/{project_id}/status" },
    get_digest: { method: "GET", path: "/api/v1/digest" },
    get_budget: { method: "GET", path: "/api/v1/projects/{project_id}/budget" },
    list_queue: { method: "GET", path: "/api/v1/projects/{project_id}/queue" },
    bump_job: { method: "POST", path: "/api/v1/projects/{project_id}/queue/{job_id}/bump" },
    search_ledger: { method: "GET", path: "/api/v1/projects/{project_id}/ledger" },
    read_ledger_after: { method: "GET", path: "/api/v1/projects/{project_id}/ledger/after" },
    list_gates: { method: "GET", path: "/api/v1/gates" },
    answer_gate: { method: "POST", path: "/api/v1/gates/{gate_id}/answer" },
    list_inputs: { method: "GET", path: "/api/v1/projects/{project_id}/inputs" },
    add_input: { method: "POST", path: "/api/v1/projects/{project_id}/inputs" },
    skip_design: { method: "POST", path: "/api/v1/projects/{project_id}/build" },
    start_work: { method: "POST", path: "/api/v1/projects/{project_id}/work/start" },
    pause_work: { method: "POST", path: "/api/v1/projects/{project_id}/work/pause" },
    abandon_project: { method: "POST", path: "/api/v1/projects/{project_id}/abandon" },
    run_doctor: { method: "GET", path: "/api/v1/doctor" },
    list_loops: { method: "GET", path: "/api/v1/loops" },
    list_lanes: { method: "GET", path: "/api/v1/lanes" },
    tail_lane: { method: "GET", path: "/api/v1/lanes/tail" },
    send_chat_message: { method: "POST", path: "/api/v1/chat/messages" },
    search_web: { method: "POST", path: "/api/v1/web/search" },
    fetch_web_page: { method: "POST", path: "/api/v1/web/fetch" },
  } as const satisfies Partial<Record<keyof operations, Operation>>;

  /** Left out of this version, each with its reason. */
  static readonly excluded: Partial<Record<keyof operations, string>> = {
    create_pairing_offer: "pairing is for another device; this package runs beside the hub",
    claim_pairing: "pairing is for another device",
    list_devices: "the host token only",
    revoke_device: "the host token only",
    start_workflow_run: "needs the workflows scope, which the agent token does not hold",
    get_workflow_run: "needs the workflows scope",
    list_acp_sessions: "ACP sessions belong to `vibey acp`",
    create_acp_session: "ACP sessions belong to `vibey acp`",
    get_acp_session: "ACP sessions belong to `vibey acp`",
    list_acp_session_events: "ACP sessions belong to `vibey acp`",
    append_acp_session_event: "ACP sessions belong to `vibey acp`",
    get_metrics: "the hub's own process metrics",
  };
}
