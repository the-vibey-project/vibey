use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::{Command, Output};

/// A folder holding a stand-in engine.
struct Folder(PathBuf);

impl Folder {
    fn new() -> Self {
        let path = std::env::temp_dir().join(format!("vibey-bin-{}", uuid::Uuid::new_v4()));
        std::fs::create_dir(&path).unwrap();
        let engine = path.join("vibey");
        let script = "#!/bin/sh\n[ \"$1\" = \"--version\" ] && { echo \"vibey-engine 99.0.0\"; exit 0; }\necho \"args:$*\"; exit 75\n";
        std::fs::write(&engine, script).unwrap();
        std::fs::set_permissions(&engine, std::fs::Permissions::from_mode(0o755)).unwrap();
        Self(path)
    }

    fn run(&self, path: &std::path::Path, env: &[(&str, &str)]) -> Output {
        Command::new(env!("CARGO_BIN_EXE_vibey"))
            .args(["new", "x y"])
            .env_clear()
            .env("PATH", path)
            .env("HOME", &self.0)
            .envs(env.iter().copied())
            .output()
            .unwrap()
    }
}

impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

#[test]
fn the_command_hands_arguments_and_the_exit_code_through() {
    let folder = Folder::new();
    let said = folder.run(&folder.0, &[]);
    assert_eq!(String::from_utf8_lossy(&said.stdout), "args:new x y\n");
    assert_eq!(said.status.code(), Some(75));
}

#[test]
fn a_probed_launcher_says_nothing_and_exits_at_once() {
    let folder = Folder::new();
    let said = folder.run(&folder.0, &[("VIBEY_LAUNCHER_PROBE", "1")]);
    assert_eq!((said.status.code(), said.stdout.len()), (Some(1), 0));
}

#[test]
fn with_no_engine_and_no_consent_it_exits_78_and_says_what_to_run() {
    let folder = Folder::new();
    let said = folder.run(&folder.0.join("none"), &[]);
    assert_eq!(said.status.code(), Some(78));
    assert!(String::from_utf8_lossy(&said.stderr).contains("uv tool install"));
}
