use std::fs::OpenOptions;
use std::io::Read;
use std::os::unix::fs::{MetadataExt, OpenOptionsExt};
use std::path::PathBuf;

use rustix::fs::OFlags;

use super::interfaces::token_file_interface::TokenFileInterface;
use crate::Error;

pub struct TokenFile {
    path: PathBuf,
}

impl TokenFile {
    pub fn new(path: impl Into<PathBuf>) -> Self {
        Self { path: path.into() }
    }
}

impl TokenFileInterface for TokenFile {
    fn read(&self) -> Result<String, Error> {
        let refuse = |what: &str| Error::Config(format!("{what}: {}", self.path.display()));
        let flags = i32::try_from((OFlags::NOFOLLOW | OFlags::NONBLOCK).bits()).unwrap_or_default();
        let mut file = OpenOptions::new()
            .read(true)
            .custom_flags(flags)
            .open(&self.path)
            .map_err(|_| refuse("the agent token cannot be opened"))?;
        let found = file.metadata().map_err(|_| refuse("the agent token cannot be read"))?;
        let owner = rustix::process::geteuid().as_raw();
        if !found.is_file() || found.uid() != owner || found.mode() & 0o077 != 0 || found.len() > 4096 {
            return Err(refuse("the agent token is not an owner-only regular file"));
        }
        let mut text = String::new();
        file.read_to_string(&mut text)
            .map_err(|_| refuse("no usable token in"))?;
        let token = text.trim();
        if token.is_empty() || !token.bytes().all(|byte| byte.is_ascii_graphic()) {
            return Err(refuse("no usable token in"));
        }
        Ok(token.to_owned())
    }
}
