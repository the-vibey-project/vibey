mod common;

use std::os::unix::fs::{OpenOptionsExt, PermissionsExt};
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;

use common::{FakeHub, Repository};
use serde_json::{Map, json};
use vibey_engine::engine::interfaces::engine_interface::EngineInterface;
use vibey_engine::engine::interfaces::system_interface::Captured;
use vibey_engine::hub::hub_discovery::HubDiscovery;
use vibey_engine::hub::interfaces::hub_discovery_interface::HubDiscoveryInterface;
use vibey_engine::hub::interfaces::token_file_interface::TokenFileInterface;
use vibey_engine::hub::interfaces::transport_interface::TransportInterface;
use vibey_engine::hub::operation::{CallOptions, Operation};
use vibey_engine::hub::token_file::TokenFile;
use vibey_engine::hub::transport::Transport;
use vibey_engine::prelude::*;
use vibey_engine::types::GateListGatesItem;

/// The stand-in token these tests write and look for.
const MADE: &str = "made-for-this-test";

/// An owner-only folder holding a token, removed when dropped.
struct Folder(PathBuf);

impl Folder {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!("vibey-client-{}", uuid::Uuid::new_v4()));
        std::fs::create_dir(&path).unwrap();
        Self(path)
    }

    fn token(&self, name: &str, mode: u32) -> PathBuf {
        let path = self.0.join(name);
        let mut file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(&path)
            .unwrap();
        std::io::Write::write_all(&mut file, format!("{MADE}\n").as_bytes()).unwrap();
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(mode)).unwrap();
        path
    }
}

impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

fn transport(folder: &Folder, url: &str) -> Arc<Transport> {
    let token = TokenFile::new(folder.token(&uuid::Uuid::new_v4().to_string(), 0o600));
    Arc::new(Transport::new(url, token, None, Duration::from_secs(2)).unwrap())
}

fn gate(kind: &str, options: &[&str]) -> GateListGatesItem {
    serde_json::from_value(json!({
        "gate_id": "g1", "kind": kind, "options": options, "answer_with": "", "default_answer": null,
        "job_id": null, "project_id": "p", "project_name": "n", "prompt": "?", "raised_at": "",
        "timeout_at": null,
    }))
    .unwrap()
}

#[test]
fn a_token_others_can_read_or_a_link_to_one_is_refused() {
    let folder = Folder::new();
    let open = TokenFile::new(folder.token("open", 0o644));
    assert!(open.read().unwrap_err().to_string().contains("owner-only"));
    let link = folder.0.join("link");
    std::os::unix::fs::symlink(folder.token("real", 0o600), &link).unwrap();
    assert!(
        TokenFile::new(link)
            .read()
            .unwrap_err()
            .to_string()
            .contains("cannot be opened")
    );
}

#[test]
fn only_a_loopback_literal_is_ever_called() {
    for url in [
        "http://localhost:1",
        "http://10.0.0.1:1",
        "http://evil.example:1",
        "http://127.0.0.1.nip.io:1",
    ] {
        let refused = Transport::new(url, TokenFile::new("/none"), None, Duration::from_secs(1));
        assert!(refused.is_err(), "{url}");
    }
    assert!(Transport::new("http://[::1]:1", TokenFile::new("/none"), None, Duration::from_secs(1)).is_ok());
}

#[tokio::test]
async fn a_call_presents_the_token_and_errors_never_carry_it() {
    let folder = Folder::new();
    let hub = FakeHub::serve(|_, _| (409, String::new(), r#"{"detail":"already answered"}"#.into())).await;
    let error = transport(&folder, &hub.url)
        .call::<serde_json::Value>(Operation::ListProjects, CallOptions::default())
        .await
        .unwrap_err();
    assert!(matches!(error, Error::Refused { status: 409, .. }));
    assert!(!format!("{error:?} {error}").contains(MADE));
    assert!(
        hub.asked.lock().unwrap()[0]
            .head
            .contains(&format!("authorization: Bearer {MADE}"))
    );
}

#[tokio::test]
async fn a_redirect_is_not_followed() {
    let folder = Folder::new();
    let hub = FakeHub::serve(|_, _| (302, "location: http://evil.example/\r\n".into(), String::new())).await;
    let called = transport(&folder, &hub.url)
        .call::<serde_json::Value>(Operation::ListProjects, CallOptions::default())
        .await;
    assert!(matches!(called, Err(Error::Refused { status: 302, .. })));
    assert_eq!(hub.count(), 1);
}

#[tokio::test]
async fn a_dropped_read_is_retried_and_a_dropped_write_is_not() {
    let folder = Folder::new();
    let hub = FakeHub::serve(|_, _| (0, String::new(), String::new())).await;
    let transport = transport(&folder, &hub.url);
    let read = transport
        .call::<serde_json::Value>(Operation::ListProjects, CallOptions::default())
        .await;
    assert!(matches!(read, Err(Error::Unreachable(_))));
    assert_eq!(hub.count(), 3);
    let options = CallOptions {
        path: &[("project_id", "p")],
        ..CallOptions::default()
    };
    assert!(
        transport
            .call::<serde_json::Value>(Operation::StartWork, options)
            .await
            .is_err()
    );
    assert_eq!(hub.count(), 4);
}

#[tokio::test]
async fn a_path_value_cannot_leave_its_place() {
    let folder = Folder::new();
    let hub = FakeHub::serve(|_, _| (200, String::new(), "{}".into())).await;
    let transport = transport(&folder, &hub.url);
    for value in Repository::json("clients/shared/cases/refused-path-values.json")
        .as_array()
        .unwrap()
    {
        let path = [("project_id", value.as_str().unwrap())];
        let options = CallOptions {
            path: &path,
            ..CallOptions::default()
        };
        assert!(
            transport
                .call::<serde_json::Value>(Operation::GetBudget, options)
                .await
                .is_err(),
            "{value}"
        );
    }
    assert_eq!(hub.count(), 0);
    let path = [("project_id", "a/b ?")];
    let options = CallOptions {
        path: &path,
        ..CallOptions::default()
    };
    transport
        .call::<serde_json::Value>(Operation::GetBudget, options)
        .await
        .unwrap();
    assert!(
        hub.asked.lock().unwrap()[0]
            .head
            .starts_with("GET /api/v1/projects/a%2Fb%20%3F/budget ")
    );
}

#[tokio::test]
async fn events_follow_the_seq_cursor_with_nothing_lost_or_repeated() {
    let folder = Folder::new();
    let hub = FakeHub::serve(|_, asked| {
        let after: i64 = asked
            .head
            .split("seq=")
            .nth(1)
            .unwrap()
            .split(' ')
            .next()
            .unwrap()
            .parse()
            .unwrap();
        let events: Vec<_> = (1..=3)
            .filter(|seq| *seq > after)
            .take(2)
            .map(|seq| {
                json!({
                    "seq": seq, "causation_id": null, "correlation_id": "c", "cycle": 0, "digest": "d",
                    "engine_id": null, "event_id": "e", "job_id": null, "kind": "k", "payload": {},
                    "phase": "design", "produced_at": "", "project_id": "p", "provenance": "", "new_key": 1,
                })
            })
            .collect();
        (
            200,
            String::new(),
            json!({"events": events, "last_seq": 3, "project_id": "p"}).to_string(),
        )
    })
    .await;
    let mut feed = EventFeed::new(transport(&folder, &hub.url), "p".into(), 0, false);
    let mut seen = Vec::new();
    while let Some(event) = feed.next().await.unwrap() {
        seen.push(event.seq);
    }
    assert_eq!(seen, [1, 2, 3]);
    assert_eq!(hub.count(), 3);
}

#[tokio::test]
async fn an_answer_retries_under_one_request_id_and_a_spending_403_names_the_host_command() {
    let folder = Folder::new();
    let hub = FakeHub::serve(|call, _| match call {
        0 => (0, String::new(), String::new()),
        _ => (403, String::new(), r#"{"detail":"no"}"#.into()),
    })
    .await;
    let gate = Gate::new(transport(&folder, &hub.url), gate("budget_exhausted", &[]));
    let error = gate.answer(Map::new()).await.unwrap_err();
    assert!(
        matches!(&error, Error::SpendNeedsHost { command, .. } if command == "vibey answer g1"),
        "{error}"
    );
    let asked = hub.asked.lock().unwrap();
    assert_eq!(asked.len(), 2);
    assert_eq!(asked[0].body, asked[1].body);
}

#[test]
fn spending_gates_match_the_shared_cases() {
    let folder = Folder::new();
    let transport = transport(&folder, "http://127.0.0.1:1");
    for case in Repository::json("clients/shared/cases/spending-gates.json")
        .as_array()
        .unwrap()
    {
        let kind = case["kind"].as_str().unwrap();
        let options: Vec<&str> = case["options"]
            .as_array()
            .unwrap()
            .iter()
            .filter_map(|o| o.as_str())
            .collect();
        let spends = Gate::new(Arc::clone(&transport), gate(kind, &options)).spends();
        assert_eq!(spends, case["spends"].as_bool().unwrap(), "{kind}");
    }
}

/// An engine that answers `hub status --json` with one thing.
struct Says(Captured);

impl EngineInterface for Says {
    async fn path(&self) -> Result<PathBuf, Error> {
        Ok("/vibey".into())
    }

    async fn run(&self, _args: &[&str]) -> Result<Captured, Error> {
        Ok(self.0.clone())
    }
}

#[tokio::test]
async fn discovery_follows_the_shared_cases() {
    for case in Repository::json("clients/shared/cases/discovery.json")
        .as_array()
        .unwrap()
    {
        let mut status = case["status"].clone();
        status["certificate"] = json!(null);
        status["agent_token_file"] = json!("/t");
        let engine = Says(Captured {
            code: case["exit"].as_i64().unwrap() as i32,
            stdout: status.to_string(),
            stderr: String::new(),
        });
        let found = HubDiscovery::new(&engine).find(false).await;
        assert_eq!(found.is_ok(), case["ok"].as_bool().unwrap(), "{}", case["name"]);
    }
}
