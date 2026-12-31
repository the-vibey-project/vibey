//! Every hub operation is covered or excluded; `tests/contract.rs` reads the contract to hold it.

/// An operation this crate calls.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Operation {
    HealthLive,
    HealthReady,
    ListProjects,
    CreateProject,
    GetProjectStatus,
    GetDigest,
    GetBudget,
    ListQueue,
    BumpJob,
    SearchLedger,
    ReadLedgerAfter,
    ListGates,
    AnswerGate,
    ListInputs,
    AddInput,
    SkipDesign,
    StartWork,
    PauseWork,
    AbandonProject,
    RunDoctor,
    ListLoops,
    ListLanes,
    TailLane,
    SendChatMessage,
    SearchWeb,
    FetchWebPage,
}

impl Operation {
    pub const ALL: &[Operation] = &[
        Operation::HealthLive,
        Operation::HealthReady,
        Operation::ListProjects,
        Operation::CreateProject,
        Operation::GetProjectStatus,
        Operation::GetDigest,
        Operation::GetBudget,
        Operation::ListQueue,
        Operation::BumpJob,
        Operation::SearchLedger,
        Operation::ReadLedgerAfter,
        Operation::ListGates,
        Operation::AnswerGate,
        Operation::ListInputs,
        Operation::AddInput,
        Operation::SkipDesign,
        Operation::StartWork,
        Operation::PauseWork,
        Operation::AbandonProject,
        Operation::RunDoctor,
        Operation::ListLoops,
        Operation::ListLanes,
        Operation::TailLane,
        Operation::SendChatMessage,
        Operation::SearchWeb,
        Operation::FetchWebPage,
    ];

    /// The contract's operation id, method and path.
    pub const fn describe(self) -> (&'static str, &'static str, &'static str) {
        match self {
            Operation::HealthLive => ("health_live", "GET", "/health/live"),
            Operation::HealthReady => ("health_ready", "GET", "/health/ready"),
            Operation::ListProjects => ("list_projects", "GET", "/api/v1/projects"),
            Operation::CreateProject => ("create_project", "POST", "/api/v1/projects"),
            Operation::GetProjectStatus => ("get_project_status", "GET", "/api/v1/projects/{project_id}/status"),
            Operation::GetDigest => ("get_digest", "GET", "/api/v1/digest"),
            Operation::GetBudget => ("get_budget", "GET", "/api/v1/projects/{project_id}/budget"),
            Operation::ListQueue => ("list_queue", "GET", "/api/v1/projects/{project_id}/queue"),
            Operation::BumpJob => ("bump_job", "POST", "/api/v1/projects/{project_id}/queue/{job_id}/bump"),
            Operation::SearchLedger => ("search_ledger", "GET", "/api/v1/projects/{project_id}/ledger"),
            Operation::ReadLedgerAfter => ("read_ledger_after", "GET", "/api/v1/projects/{project_id}/ledger/after"),
            Operation::ListGates => ("list_gates", "GET", "/api/v1/gates"),
            Operation::AnswerGate => ("answer_gate", "POST", "/api/v1/gates/{gate_id}/answer"),
            Operation::ListInputs => ("list_inputs", "GET", "/api/v1/projects/{project_id}/inputs"),
            Operation::AddInput => ("add_input", "POST", "/api/v1/projects/{project_id}/inputs"),
            Operation::SkipDesign => ("skip_design", "POST", "/api/v1/projects/{project_id}/build"),
            Operation::StartWork => ("start_work", "POST", "/api/v1/projects/{project_id}/work/start"),
            Operation::PauseWork => ("pause_work", "POST", "/api/v1/projects/{project_id}/work/pause"),
            Operation::AbandonProject => ("abandon_project", "POST", "/api/v1/projects/{project_id}/abandon"),
            Operation::RunDoctor => ("run_doctor", "GET", "/api/v1/doctor"),
            Operation::ListLoops => ("list_loops", "GET", "/api/v1/loops"),
            Operation::ListLanes => ("list_lanes", "GET", "/api/v1/lanes"),
            Operation::TailLane => ("tail_lane", "GET", "/api/v1/lanes/tail"),
            Operation::SendChatMessage => ("send_chat_message", "POST", "/api/v1/chat/messages"),
            Operation::SearchWeb => ("search_web", "POST", "/api/v1/web/search"),
            Operation::FetchWebPage => ("fetch_web_page", "POST", "/api/v1/web/fetch"),
        }
    }
}

/// Left out of this version, each with its reason.
pub const EXCLUDED: &[(&str, &str)] = &[
    (
        "create_pairing_offer",
        "pairing is for another device; this package runs beside the hub",
    ),
    ("claim_pairing", "pairing is for another device"),
    ("list_devices", "the host token only"),
    ("revoke_device", "the host token only"),
    (
        "start_workflow_run",
        "needs the workflows scope, which the agent token does not hold",
    ),
    ("get_workflow_run", "needs the workflows scope"),
    ("list_acp_sessions", "ACP sessions belong to `vibey acp`"),
    ("create_acp_session", "ACP sessions belong to `vibey acp`"),
    ("get_acp_session", "ACP sessions belong to `vibey acp`"),
    ("list_acp_session_events", "ACP sessions belong to `vibey acp`"),
    ("append_acp_session_event", "ACP sessions belong to `vibey acp`"),
    ("get_metrics", "the hub's own process metrics"),
];

/// What goes with one call.
#[derive(Debug, Default)]
pub struct CallOptions<'a> {
    pub path: &'a [(&'a str, &'a str)],
    pub query: Vec<(&'a str, String)>,
    pub body: Option<serde_json::Value>,
    /// True only when sending the same call twice does the work once.
    pub repeatable: bool,
}
