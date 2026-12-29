use std::ffi::CString;

use vibey_engine::Error;

use crate::status::vibey_status;

/// Why a call failed. Free it with `vibey_error_free`.
pub struct Failure {
    pub(crate) status: vibey_status,
    pub(crate) message: CString,
    pub(crate) http_status: u16,
    pub(crate) exit_code: i32,
    pub(crate) command: Option<CString>,
}

impl Failure {
    pub(crate) fn new(status: vibey_status, message: &str) -> Self {
        Self {
            status,
            message: Self::text(message),
            http_status: 0,
            exit_code: 0,
            command: None,
        }
    }

    pub(crate) fn argument(message: &str) -> Self {
        Self::new(vibey_status::VIBEY_ERROR_ARGUMENT, message)
    }

    /// A C string cannot hold a NUL, so one inside the text is dropped.
    pub(crate) fn text(text: &str) -> CString {
        CString::new(text.replace('\0', "")).unwrap_or_default()
    }
}

impl From<Error> for Failure {
    fn from(error: Error) -> Self {
        let status = match &error {
            Error::Config(_) => vibey_status::VIBEY_ERROR_CONFIG,
            Error::Command { .. } => vibey_status::VIBEY_ERROR_COMMAND,
            Error::HubDown(_) => vibey_status::VIBEY_ERROR_HUB_DOWN,
            Error::Refused { .. } => vibey_status::VIBEY_ERROR_REFUSED,
            Error::Unreachable(_) => vibey_status::VIBEY_ERROR_UNREACHABLE,
            Error::SpendNeedsHost { .. } => vibey_status::VIBEY_ERROR_SPEND_NEEDS_HOST,
        };
        let mut failure = Self::new(status, &error.to_string());
        match error {
            Error::Refused { status, .. } => failure.http_status = status,
            Error::Command { code, .. } => failure.exit_code = code,
            Error::SpendNeedsHost { command, .. } => failure.command = Some(Self::text(&command)),
            _ => {}
        }
        failure
    }
}
