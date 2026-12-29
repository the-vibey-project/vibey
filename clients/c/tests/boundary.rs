//! What the C functions refuse before anything reaches the hub.

#[path = "../../rust/tests/common/mod.rs"]
mod common;

use std::ffi::{CStr, CString, c_char};
use std::ptr::{null, null_mut};

use common::{FakeHub, Repository};
use vibey::{Client, Failure, vibey_status};

struct Caller {
    client: *mut Client,
}

// The client is documented as usable from any thread.
unsafe impl Send for Caller {}
unsafe impl Sync for Caller {}

impl Caller {
    fn new(url: &str) -> Self {
        let url = CString::new(url).unwrap();
        let mut client = null_mut();
        let status = unsafe {
            vibey::vibey_connect_to(
                url.as_ptr(),
                c"/nowhere/agent.token".as_ptr(),
                null(),
                &mut client,
                null_mut(),
            )
        };
        assert_eq!(status, vibey_status::VIBEY_OK);
        Self { client }
    }

    fn call(&self, operation: &CStr, arguments: *const c_char) -> (vibey_status, String) {
        let (mut answer, mut error): (_, *mut Failure) = (null_mut(), null_mut());
        let status = unsafe { vibey::vibey_call(self.client, operation.as_ptr(), arguments, &mut answer, &mut error) };
        assert!(answer.is_null());
        let message = unsafe { CStr::from_ptr(vibey::vibey_error_message(error)) }
            .to_str()
            .unwrap()
            .to_owned();
        assert_eq!(unsafe { vibey::vibey_error_status(error) }, status);
        unsafe { vibey::vibey_error_free(error) };
        (status, message)
    }
}

impl Drop for Caller {
    fn drop(&mut self) {
        unsafe { vibey::vibey_client_free(self.client) };
    }
}

#[tokio::test]
async fn a_call_that_is_wrong_is_refused_and_nothing_is_sent() {
    let hub = FakeHub::serve(|_, _| (200, String::new(), "{}".to_owned())).await;
    let caller = Caller::new(&hub.url);
    let cases: [(&CStr, *const c_char, &str); 8] = [
        (c"no_such_thing", null(), "no such operation: no_such_thing"),
        (
            c"revoke_device",
            c"{\"device_id\": \"d\"}".as_ptr(),
            "no such operation: revoke_device",
        ),
        (c"list_projects", c"[1]".as_ptr(), "arguments is not a JSON object"),
        (c"list_projects", c"\xff".as_ptr(), "arguments is not UTF-8"),
        (
            c"list_gates",
            c"{\"project_id\": []}".as_ptr(),
            "project_id must be text",
        ),
        (c"answer_gate", c"{\"gate_id\": \"g\"}".as_ptr(), "vibey_answer_gate"),
        (
            c"abandon_project",
            c"{\"project_id\": \"p\"}".as_ptr(),
            "say body.dry_run",
        ),
        (
            c"abandon_project",
            c"{\"project_id\": \"p\", \"body\": {\"dry_run\": \"no\"}}".as_ptr(),
            "say body.dry_run",
        ),
    ];
    for (operation, arguments, expected) in cases {
        let (status, message) = caller.call(operation, arguments);
        assert_eq!(status, vibey_status::VIBEY_ERROR_ARGUMENT, "{expected}");
        assert!(message.contains(expected), "{message}");
    }
    assert_eq!(hub.count(), 0);
}

#[test]
fn a_path_value_that_would_change_the_route_is_refused() {
    let caller = Caller::new("http://127.0.0.1:9");
    let values = Repository::json("clients/shared/cases/refused-path-values.json");
    for value in values.as_array().unwrap() {
        let arguments = CString::new(serde_json::json!({ "project_id": value }).to_string()).unwrap();
        let (status, message) = caller.call(c"get_project_status", arguments.as_ptr());
        assert_eq!(status, vibey_status::VIBEY_ERROR_CONFIG, "{value}: {message}");
    }
}

#[test]
fn an_address_off_this_computer_is_refused() {
    let (mut client, mut error) = (null_mut(), null_mut());
    let status = unsafe {
        vibey::vibey_connect_to(
            c"http://example.com".as_ptr(),
            c"/t".as_ptr(),
            null(),
            &mut client,
            &mut error,
        )
    };
    assert_eq!(status, vibey_status::VIBEY_ERROR_CONFIG);
    assert!(client.is_null());
    unsafe { vibey::vibey_error_free(error) };
}

#[test]
fn a_missing_pointer_is_an_error_and_never_a_crash() {
    unsafe {
        let nothing = vibey_status::VIBEY_ERROR_ARGUMENT;
        assert_eq!(vibey::vibey_connect(false, null_mut(), null_mut()), nothing);
        assert_eq!(
            vibey::vibey_call(null(), null(), null(), null_mut(), null_mut()),
            nothing
        );
        assert_eq!(vibey::vibey_events_next(null_mut(), null_mut(), null_mut()), nothing);
        assert_eq!(
            vibey::vibey_run(null(), null(), 1, null_mut(), null_mut(), null_mut(), null_mut()),
            nothing
        );
        assert_eq!(vibey::vibey_error_status(null()), vibey_status::VIBEY_OK);
    }
}

#[test]
fn many_threads_may_share_one_client() {
    let caller = Caller::new("http://127.0.0.1:9");
    std::thread::scope(|scope| {
        for _ in 0..8 {
            scope.spawn(|| {
                for _ in 0..20 {
                    let (status, _) = caller.call(c"list_projects", null());
                    assert_eq!(status, vibey_status::VIBEY_ERROR_CONFIG);
                }
            });
        }
    });
}
