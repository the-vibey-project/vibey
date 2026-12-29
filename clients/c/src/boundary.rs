use std::ffi::{CStr, CString, c_char};
use std::panic::{AssertUnwindSafe, catch_unwind};

use serde_json::{Map, Value};

use crate::failure::Failure;
use crate::status::vibey_status;

/// What every exported function does on the way in and on the way out.
pub struct Boundary;

impl Boundary {
    /// Runs `work`, turning its failure, or a panic, into a status and an error.
    ///
    /// # Safety
    /// `error` is NULL or a pointer this may write to.
    pub(crate) unsafe fn guard(error: *mut *mut Failure, work: impl FnOnce() -> Result<(), Failure>) -> vibey_status {
        if !error.is_null() {
            unsafe { *error = std::ptr::null_mut() };
        }
        let done = catch_unwind(AssertUnwindSafe(work)).unwrap_or_else(|_| {
            Err(Failure::new(
                vibey_status::VIBEY_ERROR_INTERNAL,
                "vibey hit a defect; the call was stopped",
            ))
        });
        let Err(failure) = done else {
            return vibey_status::VIBEY_OK;
        };
        let status = failure.status;
        if !error.is_null() {
            unsafe { *error = Box::into_raw(Box::new(failure)) };
        }
        status
    }

    /// # Safety
    /// `text` is NULL or a NUL-terminated string that outlives the result.
    pub(crate) unsafe fn optional<'a>(name: &str, text: *const c_char) -> Result<Option<&'a str>, Failure> {
        if text.is_null() {
            return Ok(None);
        }
        let text = unsafe { CStr::from_ptr(text) }.to_str();
        text.map(Some)
            .map_err(|_| Failure::argument(&format!("{name} is not UTF-8")))
    }

    /// # Safety
    /// As `optional`.
    pub(crate) unsafe fn text<'a>(name: &str, text: *const c_char) -> Result<&'a str, Failure> {
        unsafe { Self::optional(name, text) }?.ok_or_else(|| Failure::argument(&format!("{name} is NULL")))
    }

    /// A JSON object; NULL is an empty one.
    ///
    /// # Safety
    /// As `optional`.
    pub(crate) unsafe fn object(name: &str, text: *const c_char) -> Result<Map<String, Value>, Failure> {
        let text = unsafe { Self::optional(name, text) }?.unwrap_or("{}");
        serde_json::from_str(text).map_err(|error| Failure::argument(&format!("{name} is not a JSON object: {error}")))
    }

    pub(crate) fn required<T>(name: &str, pointer: *const T) -> Result<(), Failure> {
        if pointer.is_null() {
            Err(Failure::argument(&format!("{name} is NULL")))
        } else {
            Ok(())
        }
    }

    /// Hands a string to the caller, who frees it with `vibey_string_free`.
    pub(crate) fn give(text: &str) -> *mut c_char {
        CString::into_raw(Failure::text(text))
    }

    /// # Safety
    /// `handle` is NULL or came from this library and is not freed yet.
    pub(crate) unsafe fn free<T>(handle: *mut T) {
        if !handle.is_null() {
            let _ = catch_unwind(AssertUnwindSafe(|| drop(unsafe { Box::from_raw(handle) })));
        }
    }
}
