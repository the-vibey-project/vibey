use std::ffi::OsString;
use std::path::{Path, PathBuf};

use crate::Error;

/// What a command said.
#[derive(Debug, Clone)]
pub struct Captured {
    pub code: i32,
    pub stdout: String,
    pub stderr: String,
}

/// Everything the launcher asks of the machine, so a test can answer instead.
#[allow(async_fn_in_trait)]
pub trait SystemInterface {
    fn env(&self, name: &str) -> Option<OsString>;
    /// `macos`, `linux` or another `std::env::consts::OS`.
    fn platform(&self) -> &str;
    fn arch(&self) -> &str;
    fn musl(&self) -> bool;
    fn interactive(&self) -> bool;
    /// The real path of an executable file, or none.
    fn executable(&self, path: &Path) -> Option<PathBuf>;
    async fn capture(&self, command: &Path, args: &[&str], env: &[(&str, &str)]) -> Captured;
    /// Runs with this process's own input and output; the exit code.
    async fn inherit(&self, command: &Path, args: &[&str]) -> Result<i32, Error>;
    fn confirm(&self, question: &str) -> bool;
    fn say(&self, line: &str);
    async fn download(&self, url: &str) -> Result<Vec<u8>, Error>;
}
