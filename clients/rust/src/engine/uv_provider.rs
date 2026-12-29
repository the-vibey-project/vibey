use std::os::unix::fs::{DirBuilderExt, PermissionsExt};
use std::path::{Path, PathBuf};
use std::sync::Arc;

use sha2::{Digest, Sha256};

use super::interfaces::system_interface::SystemInterface;
use super::interfaces::uv_provider_interface::UvProviderInterface;
use super::uv_release;
use crate::Error;

/// A uv to install the engine with: the machine's own, else the pinned, checked download.
pub struct UvProvider<S> {
    system: Arc<S>,
}

impl<S: SystemInterface> UvProvider<S> {
    pub fn new(system: Arc<S>) -> Self {
        Self { system }
    }

    fn directory(&self) -> Option<PathBuf> {
        let set = |name| {
            self.system
                .env(name)
                .filter(|value| !value.is_empty())
                .map(PathBuf::from)
        };
        let cache = set("XDG_CACHE_HOME").or_else(|| set("HOME").map(|home| home.join(".cache")))?;
        Some(cache.join("vibey-engine").join(format!("uv-{}", uv_release::VERSION)))
    }

    fn failed(what: &str, error: std::io::Error) -> Error {
        Error::Command {
            message: format!("could not {what} uv: {error}"),
            code: 1,
        }
    }

    async fn unpack(&self, archive: &[u8], scratch: &Path, target: &str, destination: &Path) -> Result<(), Error> {
        let file = scratch.join("uv.tar.gz");
        std::fs::write(&file, archive).map_err(|error| Self::failed("save", error))?;
        let (file, folder) = (file.to_string_lossy(), scratch.to_string_lossy());
        let said = self
            .system
            .capture(Path::new("tar"), &["-xzf", &file, "-C", &folder], &[])
            .await;
        if said.code != 0 {
            return Err(Error::Command {
                message: format!("could not unpack uv: {}", said.stderr.trim()),
                code: 1,
            });
        }
        std::fs::rename(scratch.join(format!("uv-{target}")).join("uv"), destination)
            .and_then(|()| std::fs::set_permissions(destination, std::fs::Permissions::from_mode(0o755)))
            .map_err(|error| Self::failed("install", error))
    }
}

impl<S: SystemInterface> UvProviderInterface for UvProvider<S> {
    fn find(&self) -> Option<PathBuf> {
        let path = self.system.env("PATH").unwrap_or_default();
        std::env::split_paths(&path)
            .filter(|directory| !directory.as_os_str().is_empty())
            .find_map(|directory| self.system.executable(&directory.join("uv")))
            .or_else(|| self.system.executable(&self.directory()?.join("uv")))
    }

    fn target(&self) -> Result<String, Error> {
        let cpu = match self.system.arch() {
            "aarch64" => Some("aarch64"),
            "x86_64" => Some("x86_64"),
            _ => None,
        };
        let os = match self.system.platform() {
            "macos" => Some("apple-darwin"),
            "linux" if self.system.musl() => Some("unknown-linux-musl"),
            "linux" => Some("unknown-linux-gnu"),
            _ => None,
        };
        match (cpu, os) {
            (Some(cpu), Some(os)) => Ok(format!("{cpu}-{os}")),
            _ => Err(Error::Config(format!(
                "vibey does not run on {}/{}",
                self.system.platform(),
                self.system.arch()
            ))),
        }
    }

    async fn download(&self) -> Result<PathBuf, Error> {
        let target = self.target()?;
        let url = uv_release::URL
            .replace("{version}", uv_release::VERSION)
            .replace("{target}", &target);
        self.system
            .say(&format!("downloading uv {} from {url}", uv_release::VERSION));
        let archive = self.system.download(&url).await?;
        let actual: String = Sha256::digest(&archive)
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect();
        if !uv_release::SHA256
            .iter()
            .any(|(name, sum)| *name == target && *sum == actual)
        {
            return Err(Error::Config(
                "the uv download does not match its pinned checksum; nothing was run".into(),
            ));
        }
        let directory = self
            .directory()
            .ok_or_else(|| Error::Config("HOME is not set".into()))?;
        let scratch = directory.join(format!("unpack-{}", uuid::Uuid::new_v4()));
        std::fs::DirBuilder::new()
            .recursive(true)
            .mode(0o700)
            .create(&scratch)
            .map_err(|error| Self::failed("make room for", error))?;
        let destination = directory.join("uv");
        let unpacked = self.unpack(&archive, &scratch, &target, &destination).await;
        let _ = std::fs::remove_dir_all(&scratch);
        unpacked.map(|()| destination)
    }
}
