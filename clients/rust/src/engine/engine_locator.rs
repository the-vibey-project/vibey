use std::path::{Path, PathBuf};
use std::sync::Arc;

use super::interfaces::engine_locator_interface::{EngineLocatorInterface, FoundEngine};
use super::interfaces::system_interface::SystemInterface;
use super::interfaces::uv_provider_interface::UvProviderInterface;
use super::uv_provider::UvProvider;
use crate::Error;

/// Set on a version probe; a launcher that sees it exits at once, so two cannot loop.
pub const PROBE: &str = "VIBEY_LAUNCHER_PROBE";

/// Finds the real Python `vibey`, never this launcher or another one.
pub struct EngineLocator<S> {
    system: Arc<S>,
    own: Option<PathBuf>,
}

impl<S: SystemInterface> EngineLocator<S> {
    /// `own` is this launcher's real path, when this process is one.
    pub fn new(system: Arc<S>, own: Option<PathBuf>) -> Self {
        Self { system, own }
    }
}

impl<S: SystemInterface> EngineLocatorInterface for EngineLocator<S> {
    async fn find(&self) -> Result<Option<FoundEngine>, Error> {
        if let Some(chosen) = self.system.env("VIBEY_ENGINE_BIN").filter(|value| !value.is_empty()) {
            let chosen = PathBuf::from(chosen);
            return match self.probe(&chosen).await {
                Some(found) => Ok(Some(found)),
                None => Err(Error::Config(format!(
                    "VIBEY_ENGINE_BIN is not a vibey engine: {}",
                    chosen.display()
                ))),
            };
        }
        let path = self.system.env("PATH").unwrap_or_default();
        for directory in std::env::split_paths(&path).filter(|directory| !directory.as_os_str().is_empty()) {
            if let Some(found) = self.probe(&directory.join("vibey")).await {
                return Ok(Some(found));
            }
        }
        Ok(self.installed().await)
    }

    async fn installed(&self) -> Option<FoundEngine> {
        let uv = UvProvider::new(Arc::clone(&self.system)).find()?;
        let bin = self.system.capture(&uv, &["tool", "dir", "--bin"], &[]).await;
        if bin.code != 0 {
            return None;
        }
        self.probe(&Path::new(bin.stdout.trim()).join("vibey")).await
    }

    async fn probe(&self, path: &Path) -> Option<FoundEngine> {
        let real = self.system.executable(path)?;
        if self.own.as_ref() == Some(&real) {
            return None;
        }
        let said = self.system.capture(&real, &["--version"], &[(PROBE, "1")]).await;
        let version = said.stdout.strip_prefix("vibey-engine ")?.split_whitespace().next()?;
        let numbered = version.split('.').count() == 3 && version.split('.').all(|part| part.parse::<u64>().is_ok());
        (said.code == 0 && numbered).then(|| FoundEngine {
            version: version.to_owned(),
            path: real,
        })
    }
}
