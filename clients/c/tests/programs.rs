//! C and C++ programs, compiled as a user would and run against a loopback hub.

#[path = "../../rust/tests/common/mod.rs"]
mod common;

use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::OnceLock;

use common::{Asked, FakeHub};
use serde_json::json;

/// The stand-in token these tests write and look for.
const MADE: &str = "made-for-this-test";

/// An owner-only folder, removed when dropped.
struct Folder(PathBuf);

impl Folder {
    fn new(name: &str) -> Self {
        let path = std::env::temp_dir().join(format!("vibey-c-{name}-{}", std::process::id()));
        std::fs::create_dir(&path).unwrap();
        Self(path)
    }

    fn write(&self, name: &str, text: &str, mode: u32) -> PathBuf {
        let path = self.0.join(name);
        std::fs::write(&path, text).unwrap();
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(mode)).unwrap();
        path
    }
}

impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

struct Program;

impl Program {
    /// The libraries, built here because `cargo test` leaves them nowhere a linker can be told of.
    fn libraries() -> &'static Path {
        static BUILT: OnceLock<PathBuf> = OnceLock::new();
        BUILT.get_or_init(|| {
            let mut cargo = Command::new(env!("CARGO"));
            cargo.args(["build", "--quiet", "--locked", "--manifest-path"]);
            cargo.arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("Cargo.toml"));
            assert!(cargo.status().unwrap().success());
            Path::new(env!("CARGO_TARGET_TMPDIR")).parent().unwrap().join("debug")
        })
    }

    fn compile(folder: &Folder, source: &str, shared: bool) -> PathBuf {
        let here = Path::new(env!("CARGO_MANIFEST_DIR"));
        let program = folder.0.join("journey");
        let cpp = source.ends_with(".cpp");
        let mut compiler = Command::new(if cpp { "c++" } else { "cc" });
        compiler
            .arg(if cpp { "-std=c++17" } else { "-std=c99" })
            .args(["-Wall", "-Wextra", "-Wpedantic", "-Werror"])
            .arg(format!("-DVIBEY_TEST_VERSION=\"{}\"", env!("CARGO_PKG_VERSION")))
            .arg("-I")
            .arg(here.join("include"))
            .arg(here.join("tests/programs").join(source))
            .arg("-o")
            .arg(&program);
        let libraries = Self::libraries();
        if shared {
            compiler.arg("-L").arg(libraries).arg("-lvibey");
            compiler.arg(format!("-Wl,-rpath,{}", folder.0.display()));
            let (built, wanted) = if cfg!(target_os = "macos") {
                ("libvibey.dylib", "libvibey.1.dylib")
            } else {
                ("libvibey.so", "libvibey.so.1")
            };
            std::fs::copy(libraries.join(built), folder.0.join(wanted)).unwrap();
        } else {
            compiler.arg(libraries.join("libvibey.a"));
            if cfg!(target_os = "macos") {
                compiler.args(["-framework", "Security", "-framework", "CoreFoundation", "-liconv"]);
            } else {
                compiler.args(["-lpthread", "-ldl", "-lm"]);
            }
        }
        assert!(compiler.status().unwrap().success(), "{source} did not compile");
        program
    }

    fn answer(asked: &Asked) -> (u16, String, String) {
        let gate = |id: &str, kind: &str| {
            json!({"gate_id": id, "kind": kind, "options": [], "answer_with": "", "default_answer": null,
                   "job_id": null, "project_id": "p1", "project_name": "greeter", "prompt": "?",
                   "raised_at": "", "timeout_at": null})
        };
        let line = asked.head.lines().next().unwrap();
        assert!(asked.head.contains(MADE), "no token was sent: {line}");
        let (status, body) = match line.trim_end_matches(" HTTP/1.1") {
            "GET /api/v1/projects" => (200, json!({"projects": [{"name": "greeter"}]})),
            "GET /api/v1/projects/gone/status" => (404, json!({"detail": "no such project"})),
            "GET /api/v1/gates" => (
                200,
                json!({"gates": [gate("g-free", "choice"), gate("g-spend", "budget_exhausted")]}),
            ),
            "POST /api/v1/gates/g-free/answer" => (
                200,
                json!({"gate_id": "g-free", "kind": "choice", "project_id": "p1", "answer": {"choice": "yes"},
                   "answered_at": "", "answered_by": "agent", "replayed": false, "request_id": null}),
            ),
            "POST /api/v1/gates/g-spend/answer" => (403, json!({"detail": "needs the spend scope"})),
            "GET /api/v1/projects/p1/ledger/after?seq=0" => (
                200,
                json!({"project_id": "p1", "last_seq": 1, "events": [{"seq": 1, "event_id": "e1", "project_id": "p1", "kind": "x", "payload": {},
                                   "causation_id": null, "correlation_id": "c", "cycle": 1, "digest": "d",
                                   "engine_id": null, "job_id": null, "phase": "design", "produced_at": "",
                                   "provenance": "engine"}]}),
            ),
            "GET /api/v1/projects/p1/ledger/after?seq=1" => {
                (200, json!({"project_id": "p1", "last_seq": 1, "events": []}))
            }
            other => panic!("the program asked for {other}"),
        };
        (status, String::new(), body.to_string())
    }

    async fn journey(name: &str, source: &str, shared: bool) {
        let folder = Folder::new(name);
        let program = Self::compile(&folder, source, shared);
        let token = folder.write("agent.token", &format!("{MADE}\n"), 0o600);
        let engine = format!("#!/bin/sh\necho \"vibey-engine {}\"\n", env!("CARGO_PKG_VERSION"));
        let engine = folder.write("engine", &engine, 0o755);
        let hub = FakeHub::serve(|_, asked| Self::answer(asked)).await;
        let ran = tokio::process::Command::new(program)
            .arg(&hub.url)
            .arg(token)
            .env("VIBEY_ENGINE_BIN", engine)
            .output()
            .await
            .unwrap();
        let said = String::from_utf8_lossy(&ran.stderr);
        assert!(
            ran.status.success(),
            "{source} (shared: {shared}): {} {said}",
            ran.status
        );
    }
}

#[tokio::test(flavor = "multi_thread")]
async fn a_c_program_uses_the_shared_library() {
    Program::journey("c-shared", "journey.c", true).await;
}

#[tokio::test(flavor = "multi_thread")]
async fn a_c_program_uses_the_static_library() {
    Program::journey("c-static", "journey.c", false).await;
}

#[tokio::test(flavor = "multi_thread")]
async fn a_cpp_program_uses_the_shared_library() {
    Program::journey("cpp-shared", "journey.cpp", true).await;
}
