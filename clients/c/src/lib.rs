//! The C interface of `vibey-engine`. `include/vibey/vibey.h` is generated from this file.
//!
//! Every function that can fail returns a `vibey_status`, and writes an error when the caller
//! gave it somewhere to. No panic leaves this library.
#![allow(clippy::missing_safety_doc)]

mod boundary;
mod client;
mod events;
mod failure;
mod session;
mod status;

use std::ffi::{c_char, c_int};
use std::sync::Arc;

use boundary::Boundary;
pub use client::Client;
pub use events::Events;
pub use failure::Failure;
use session::Session;
pub use status::vibey_status;

/// This library's version, which is the version of the engine it expects.
#[unsafe(no_mangle)]
pub extern "C" fn vibey_version() -> *const c_char {
    concat!(env!("CARGO_PKG_VERSION"), "\0").as_ptr().cast()
}

/// Finds the hub on this computer through the installed engine. With `start_hub`, runs
/// `vibey hub start` when it is not running. With no engine installed it asks on the terminal
/// before installing one, and without a terminal needs `VIBEY_ENGINE_INSTALL=yes`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_connect(
    start_hub: bool,
    client: *mut *mut Client,
    error: *mut *mut Failure,
) -> vibey_status {
    unsafe {
        Boundary::guard(error, || {
            Boundary::required("client", client)?;
            *client = std::ptr::null_mut();
            let session = Arc::new(Session::connect(start_hub)?);
            *client = Box::into_raw(Box::new(Client { session }));
            Ok(())
        })
    }
}

/// Connects to a hub at a loopback address you already know. `certificate` is the PEM file to
/// trust, or NULL. Nothing is sent until the first call.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_connect_to(
    url: *const c_char,
    token_file: *const c_char,
    certificate: *const c_char,
    client: *mut *mut Client,
    error: *mut *mut Failure,
) -> vibey_status {
    unsafe {
        Boundary::guard(error, || {
            Boundary::required("client", client)?;
            *client = std::ptr::null_mut();
            let url = Boundary::text("url", url)?;
            let token_file = Boundary::text("token_file", token_file)?;
            let certificate = Boundary::optional("certificate", certificate)?;
            let session = Arc::new(Session::connect_to(url, token_file, certificate)?);
            *client = Box::into_raw(Box::new(Client { session }));
            Ok(())
        })
    }
}

/// Frees a client. NULL is allowed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_client_free(client: *mut Client) {
    unsafe { Boundary::free(client) }
}

/// Calls a hub operation by its id in `docs/reference/hub-api.json`, such as `list_projects`.
/// `arguments` is a JSON object of its path and query values by name, with the request under
/// `body`; NULL when it takes none. `answer` receives the hub's JSON; free it with
/// `vibey_string_free`. Answering a gate has its own function, and `abandon_project` must say
/// `body.dry_run`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_call(
    client: *const Client,
    operation: *const c_char,
    arguments: *const c_char,
    answer: *mut *mut c_char,
    error: *mut *mut Failure,
) -> vibey_status {
    unsafe {
        Boundary::guard(error, || {
            Boundary::required("answer", answer)?;
            *answer = std::ptr::null_mut();
            Boundary::required("client", client)?;
            let operation = Boundary::text("operation", operation)?;
            let arguments = Boundary::object("arguments", arguments)?;
            *answer = Boundary::give(&(*client).session.call(operation, arguments)?.to_string());
            Ok(())
        })
    }
}

/// Answers a gate with a JSON object such as `{"choice": "yes"}`. A dropped connection is
/// retried under one request id: yours, or a new one when `request_id` is NULL. A gate that
/// spends money is `VIBEY_ERROR_SPEND_NEEDS_HOST`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_answer_gate(
    client: *const Client,
    gate_id: *const c_char,
    gate_answer: *const c_char,
    request_id: *const c_char,
    answer: *mut *mut c_char,
    error: *mut *mut Failure,
) -> vibey_status {
    unsafe {
        Boundary::guard(error, || {
            Boundary::required("answer", answer)?;
            *answer = std::ptr::null_mut();
            Boundary::required("client", client)?;
            Boundary::required("gate_answer", gate_answer)?;
            let gate_id = Boundary::text("gate_id", gate_id)?;
            let gate_answer = Boundary::object("gate_answer", gate_answer)?;
            let request_id = Boundary::optional("request_id", request_id)?;
            *answer = Boundary::give(
                &(*client)
                    .session
                    .answer_gate(gate_id, gate_answer, request_id)?
                    .to_string(),
            );
            Ok(())
        })
    }
}

/// Opens a project's ledger after `after`, a `seq`; 0 is the start.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_events_open(
    client: *const Client,
    project_id: *const c_char,
    after: i64,
    events: *mut *mut Events,
    error: *mut *mut Failure,
) -> vibey_status {
    unsafe {
        Boundary::guard(error, || {
            Boundary::required("events", events)?;
            *events = std::ptr::null_mut();
            Boundary::required("client", client)?;
            let session = Arc::clone(&(*client).session);
            let feed = session.feed(Boundary::text("project_id", project_id)?, after);
            *events = Box::into_raw(Box::new(Events { session, feed }));
            Ok(())
        })
    }
}

/// The next event as JSON, or `VIBEY_OK` with `event` NULL once caught up. Call it again later
/// for what came since: none is skipped or repeated. Free the event with `vibey_string_free`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_events_next(
    events: *mut Events,
    event: *mut *mut c_char,
    error: *mut *mut Failure,
) -> vibey_status {
    unsafe {
        Boundary::guard(error, || {
            Boundary::required("event", event)?;
            *event = std::ptr::null_mut();
            Boundary::required("events", events)?;
            let Events { session, feed } = &mut *events;
            if let Some(found) = session.next(feed)? {
                *event = Boundary::give(&found.to_string());
            }
            Ok(())
        })
    }
}

/// Frees an event feed. NULL is allowed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_events_free(events: *mut Events) {
    unsafe { Boundary::free(events) }
}

/// Runs `vibey` with `count` arguments, for what the hub does not carry. `VIBEY_OK` means it
/// ran: `exit_code` says how it went. `output` and `errors` receive what it printed; either may
/// be NULL if you do not want it. Free them with `vibey_string_free`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_run(
    client: *const Client,
    arguments: *const *const c_char,
    count: usize,
    exit_code: *mut c_int,
    output: *mut *mut c_char,
    errors: *mut *mut c_char,
    error: *mut *mut Failure,
) -> vibey_status {
    unsafe {
        Boundary::guard(error, || {
            for given in [output, errors].into_iter().filter(|given| !given.is_null()) {
                *given = std::ptr::null_mut();
            }
            Boundary::required("client", client)?;
            Boundary::required("exit_code", exit_code)?;
            if count > 0 {
                Boundary::required("arguments", arguments)?;
            }
            let words: Result<Vec<&str>, Failure> = (0..count)
                .map(|index| Boundary::text("an argument", *arguments.add(index)))
                .collect();
            let said = (*client).session.run(&words?)?;
            *exit_code = said.code;
            for (given, text) in [(output, &said.stdout), (errors, &said.stderr)] {
                if !given.is_null() {
                    *given = Boundary::give(text);
                }
            }
            Ok(())
        })
    }
}

/// Frees a string this library gave you. NULL is allowed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_string_free(text: *mut c_char) {
    if !text.is_null() {
        drop(unsafe { std::ffi::CString::from_raw(text) });
    }
}

/// The error's status; `VIBEY_OK` for NULL.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_error_status(error: *const Failure) -> vibey_status {
    unsafe { error.as_ref() }.map_or(vibey_status::VIBEY_OK, |error| error.status)
}

/// What went wrong, in words. It belongs to the error; never free it. Never holds the token.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_error_message(error: *const Failure) -> *const c_char {
    unsafe { error.as_ref() }.map_or(c"".as_ptr(), |error| error.message.as_ptr())
}

/// The hub's HTTP status for `VIBEY_ERROR_REFUSED`, otherwise 0.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_error_http_status(error: *const Failure) -> c_int {
    unsafe { error.as_ref() }.map_or(0, |error| c_int::from(error.http_status))
}

/// The command's exit code for `VIBEY_ERROR_COMMAND`, otherwise 0.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_error_exit_code(error: *const Failure) -> c_int {
    unsafe { error.as_ref() }.map_or(0, |error| error.exit_code)
}

/// What to run on the host for `VIBEY_ERROR_SPEND_NEEDS_HOST`, otherwise NULL. It belongs to
/// the error; never free it.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_error_command(error: *const Failure) -> *const c_char {
    let command = unsafe { error.as_ref() }.and_then(|error| error.command.as_ref());
    command.map_or(std::ptr::null(), |command| command.as_ptr())
}

/// Frees an error. NULL is allowed.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn vibey_error_free(error: *mut Failure) {
    unsafe { Boundary::free(error) }
}
