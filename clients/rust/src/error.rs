/// Every error this crate raises on purpose.
#[derive(Debug, thiserror::Error)]
pub enum Error {
    /// The machine or its files are not as they must be; nothing was sent or run.
    #[error("{0}")]
    Config(String),
    /// A command of the engine or of uv failed with this exit code.
    #[error("{message}")]
    Command { message: String, code: i32 },
    /// The hub is not running.
    #[error("{0}")]
    HubDown(String),
    /// The hub refused a call.
    #[error("the hub refused (HTTP {status}): {detail}")]
    Refused { status: u16, detail: String },
    /// The hub did not answer.
    #[error("the hub did not answer: {0}")]
    Unreachable(String),
    /// A gate whose answer spends money: only the person at the computer answers it.
    #[error("this gate spends money, so it is answered on the host: {command}")]
    SpendNeedsHost { gate_id: String, command: String },
}

impl Error {
    /// What the `vibey` command exits with for this error.
    pub fn exit_code(&self) -> i32 {
        match self {
            Error::Config(_) => 78,
            Error::Command { code, .. } => *code,
            Error::HubDown(_) | Error::SpendNeedsHost { .. } => 3,
            Error::Refused { .. } | Error::Unreachable(_) => 1,
        }
    }
}
