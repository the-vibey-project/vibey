use std::ffi::OsString;
use std::io::{IsTerminal, Write};
use std::os::unix::fs::PermissionsExt;
use std::path::{Path, PathBuf};
use std::process::Stdio;

use super::interfaces::system_interface::{Captured, SystemInterface};
use crate::Error;

#[derive(Debug, Default, Clone, Copy)]
pub struct NativeSystem;

impl SystemInterface for NativeSystem {
    fn env(&self, name: &str) -> Option<OsString> {
        std::env::var_os(name)
    }

    fn platform(&self) -> &str {
        std::env::consts::OS
    }

    fn arch(&self) -> &str {
        std::env::consts::ARCH
    }

    fn musl(&self) -> bool {
        // A musl binary runs anywhere, so the machine is asked, not the build.
        cfg!(target_os = "linux") && Path::new("/etc/alpine-release").exists()
    }

    fn interactive(&self) -> bool {
        std::io::stdin().is_terminal() && std::io::stderr().is_terminal()
    }

    fn executable(&self, path: &Path) -> Option<PathBuf> {
        let real = path.canonicalize().ok()?;
        let found = real.metadata().ok()?;
        (found.is_file() && found.permissions().mode() & 0o111 != 0).then_some(real)
    }

    async fn capture(&self, command: &Path, args: &[&str], env: &[(&str, &str)]) -> Captured {
        let said = tokio::process::Command::new(command)
            .args(args)
            .envs(env.iter().copied())
            .stdin(Stdio::null())
            .output()
            .await;
        match said {
            Ok(output) => Captured {
                code: output.status.code().unwrap_or(127),
                stdout: String::from_utf8_lossy(&output.stdout).into_owned(),
                stderr: String::from_utf8_lossy(&output.stderr).into_owned(),
            },
            Err(error) => Captured {
                code: 127,
                stdout: String::new(),
                stderr: error.to_string(),
            },
        }
    }

    async fn inherit(&self, command: &Path, args: &[&str]) -> Result<i32, Error> {
        let status = tokio::process::Command::new(command).args(args).status().await;
        status
            .map(|status| status.code().unwrap_or(1))
            .map_err(|error| Error::Command {
                message: format!("could not run {}: {error}", command.display()),
                code: 127,
            })
    }

    fn confirm(&self, question: &str) -> bool {
        eprint!("{question} [y/N] ");
        let _ = std::io::stderr().flush();
        let mut answer = String::new();
        std::io::stdin().read_line(&mut answer).is_ok()
            && matches!(answer.trim().to_ascii_lowercase().as_str(), "y" | "yes")
    }

    fn say(&self, line: &str) {
        eprintln!("{line}");
    }

    async fn download(&self, url: &str) -> Result<Vec<u8>, Error> {
        let failed = |error: reqwest::Error| Error::Command {
            message: format!("download failed: {error}"),
            code: 1,
        };
        let response = reqwest::get(url)
            .await
            .and_then(reqwest::Response::error_for_status)
            .map_err(failed)?;
        Ok(response.bytes().await.map_err(failed)?.to_vec())
    }
}
