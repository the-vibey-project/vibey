//! A machine a test answers for, a hub a test answers for, and the repository's files.
#![allow(dead_code)]

use std::collections::HashMap;
use std::ffi::OsString;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;
use vibey_engine::Error;
use vibey_engine::engine::interfaces::system_interface::{Captured, SystemInterface};

pub struct Repository;

impl Repository {
    pub fn text(path: &str) -> String {
        std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join("../..").join(path)).unwrap()
    }

    pub fn json(path: &str) -> serde_json::Value {
        serde_json::from_str(&Self::text(path)).unwrap()
    }
}

#[derive(Default)]
pub struct FakeSystem {
    pub env: HashMap<&'static str, &'static str>,
    pub platform: &'static str,
    pub arch: &'static str,
    pub musl: bool,
    /// Path asked for, real path given.
    pub files: Mutex<HashMap<PathBuf, PathBuf>>,
    pub versions: Mutex<HashMap<PathBuf, &'static str>>,
    pub inherited: Mutex<Vec<Vec<String>>>,
    pub said: Mutex<Vec<String>>,
    pub payload: Vec<u8>,
    /// Appears in `/tools` once something was run with inherited output.
    pub installs: Option<&'static str>,
}

impl FakeSystem {
    pub fn new() -> Self {
        Self {
            env: HashMap::from([("PATH", "/a:/b"), ("HOME", "/home/u")]),
            platform: "linux",
            arch: "x86_64",
            ..Self::default()
        }
    }

    pub fn file(self, path: &str, real: &str) -> Self {
        self.files.lock().unwrap().insert(path.into(), real.into());
        self
    }

    pub fn version(self, path: &str, version: &'static str) -> Self {
        self.versions.lock().unwrap().insert(path.into(), version);
        self
    }
}

impl SystemInterface for FakeSystem {
    fn env(&self, name: &str) -> Option<OsString> {
        self.env.get(name).map(OsString::from)
    }

    fn platform(&self) -> &str {
        self.platform
    }

    fn arch(&self) -> &str {
        self.arch
    }

    fn musl(&self) -> bool {
        self.musl
    }

    fn interactive(&self) -> bool {
        false
    }

    fn executable(&self, path: &Path) -> Option<PathBuf> {
        self.files.lock().unwrap().get(path).cloned()
    }

    async fn capture(&self, command: &Path, args: &[&str], _env: &[(&str, &str)]) -> Captured {
        let (code, stdout) = match (args.first(), self.versions.lock().unwrap().get(command)) {
            (Some(&"tool"), _) => (0, "/tools\n".to_owned()),
            (_, Some(version)) => (0, format!("vibey-engine {version}\n")),
            _ => (1, String::new()),
        };
        Captured {
            code,
            stdout,
            stderr: String::new(),
        }
    }

    async fn inherit(&self, command: &Path, args: &[&str]) -> Result<i32, Error> {
        let mut run = vec![command.display().to_string()];
        run.extend(args.iter().map(|argument| (*argument).to_owned()));
        self.inherited.lock().unwrap().push(run);
        if let Some(version) = self.installs {
            self.files
                .lock()
                .unwrap()
                .insert("/tools/vibey".into(), "/tools/vibey".into());
            self.versions.lock().unwrap().insert("/tools/vibey".into(), version);
        }
        Ok(0)
    }

    fn confirm(&self, _question: &str) -> bool {
        false
    }

    fn say(&self, line: &str) {
        self.said.lock().unwrap().push(line.to_owned());
    }

    async fn download(&self, _url: &str) -> Result<Vec<u8>, Error> {
        Ok(self.payload.clone())
    }
}

/// What the hub was asked: the request line and headers, then the body.
pub struct Asked {
    pub head: String,
    pub body: String,
}

/// A loopback hub. `answer` returns a status, extra headers and a body; status 0 drops the call.
pub struct FakeHub {
    pub url: String,
    pub asked: Arc<Mutex<Vec<Asked>>>,
}

impl FakeHub {
    pub async fn serve(answer: impl Fn(usize, &Asked) -> (u16, String, String) + Send + 'static) -> Self {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let url = format!("http://{}", listener.local_addr().unwrap());
        let asked = Arc::new(Mutex::new(Vec::new()));
        let log = Arc::clone(&asked);
        tokio::spawn(async move {
            loop {
                let (mut socket, _) = listener.accept().await.unwrap();
                let mut bytes = Vec::new();
                let request = loop {
                    let mut chunk = [0u8; 4096];
                    let read = socket.read(&mut chunk).await.unwrap_or(0);
                    bytes.extend_from_slice(&chunk[..read]);
                    let text = String::from_utf8_lossy(&bytes).into_owned();
                    if let Some((head, body)) = text.split_once("\r\n\r\n") {
                        let length = head
                            .lines()
                            .find_map(|line| line.to_ascii_lowercase().strip_prefix("content-length: ")?.parse().ok())
                            .unwrap_or(0);
                        if body.len() >= length {
                            break Asked {
                                head: head.to_owned(),
                                body: body.to_owned(),
                            };
                        }
                    }
                    if read == 0 {
                        break Asked {
                            head: text,
                            body: String::new(),
                        };
                    }
                };
                let (status, headers, body) = {
                    let mut log = log.lock().unwrap();
                    let answered = answer(log.len(), &request);
                    log.push(request);
                    answered
                };
                if status != 0 {
                    let reply = format!(
                        "HTTP/1.1 {status} X\r\ncontent-type: application/json\r\ncontent-length: {}\r\nconnection: close\r\n{headers}\r\n{body}",
                        body.len()
                    );
                    let _ = socket.write_all(reply.as_bytes()).await;
                }
                let _ = socket.shutdown().await;
            }
        });
        Self { url, asked }
    }

    pub fn count(&self) -> usize {
        self.asked.lock().unwrap().len()
    }
}
