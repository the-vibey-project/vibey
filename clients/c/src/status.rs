/// What a call came to. Everything but `VIBEY_OK` comes with an error.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[allow(non_camel_case_types, clippy::upper_case_acronyms)]
pub enum vibey_status {
    VIBEY_OK = 0,
    /// An argument was NULL, not UTF-8 or not the JSON the call takes; nothing was sent.
    VIBEY_ERROR_ARGUMENT = 1,
    /// The machine or its files are not as they must be; nothing was sent.
    VIBEY_ERROR_CONFIG = 2,
    /// A command of the engine or of uv failed; see `vibey_error_exit_code`.
    VIBEY_ERROR_COMMAND = 3,
    /// The hub is not running.
    VIBEY_ERROR_HUB_DOWN = 4,
    /// The hub refused the call; see `vibey_error_http_status`.
    VIBEY_ERROR_REFUSED = 5,
    /// The hub did not answer.
    VIBEY_ERROR_UNREACHABLE = 6,
    /// The gate spends money; `vibey_error_command` is what to run on the host.
    VIBEY_ERROR_SPEND_NEEDS_HOST = 7,
    /// A defect in this library, stopped before it could reach your program.
    VIBEY_ERROR_INTERNAL = 8,
}
