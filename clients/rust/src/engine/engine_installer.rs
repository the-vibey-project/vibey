use std::path::PathBuf;
use std::sync::Arc;

use super::engine_locator::EngineLocator;
use super::interfaces::engine_installer_interface::EngineInstallerInterface;
use super::interfaces::engine_locator_interface::{EngineLocatorInterface, FoundEngine};
use super::interfaces::system_interface::SystemInterface;
use super::interfaces::uv_provider_interface::UvProviderInterface;
use super::uv_provider::UvProvider;
use crate::Error;

/// Installs the pinned engine with uv, only after the person says yes.
pub struct EngineInstaller<S> {
    system: Arc<S>,
    uv: UvProvider<S>,
    locator: EngineLocator<S>,
    version: String,
}

impl<S: SystemInterface> EngineInstaller<S> {
    pub fn new(system: Arc<S>, own: Option<PathBuf>, version: &str) -> Self {
        Self {
            uv: UvProvider::new(Arc::clone(&system)),
            locator: EngineLocator::new(Arc::clone(&system), own),
            system,
            version: version.to_owned(),
        }
    }
}

impl<S: SystemInterface> EngineInstallerInterface for EngineInstaller<S> {
    fn command(&self) -> String {
        format!("uv tool install 'vibey-engine[hub]=={}'", self.version)
    }

    fn consented(&self, question: &str) -> bool {
        self.system
            .env("VIBEY_ENGINE_INSTALL")
            .is_some_and(|value| value == "yes")
            || (self.system.interactive() && self.system.confirm(question))
    }

    async fn install(&self) -> Result<FoundEngine, Error> {
        let uv = match self.uv.find() {
            Some(uv) => uv,
            None => self.uv.download().await?,
        };
        let requirement = format!("vibey-engine[hub]=={}", self.version);
        let code = self
            .system
            .inherit(&uv, &["tool", "install", "--reinstall", &requirement])
            .await?;
        if code != 0 {
            return Err(Error::Command {
                message: format!("uv could not install the engine (exit {code})"),
                code,
            });
        }
        self.locator
            .installed()
            .await
            .ok_or_else(|| Error::Config("the engine was installed but cannot be found".into()))
    }

    async fn ensure(&self) -> Result<FoundEngine, Error> {
        let Some(found) = self.locator.find().await? else {
            let question = format!("vibey's engine is not installed. Run: {} ?", self.command());
            if !self.consented(&question) {
                return Err(Error::Config(format!(
                    "vibey's engine is not installed. Run: {} (or set VIBEY_ENGINE_INSTALL=yes)",
                    self.command()
                )));
            }
            return self.install().await;
        };
        let chosen = self
            .system
            .env("VIBEY_ENGINE_BIN")
            .is_some_and(|value| !value.is_empty());
        if !self.older(&found.version) || chosen {
            return Ok(found);
        }
        let question = format!(
            "vibey {} is older than {}. Run: {} ?",
            found.version,
            self.version,
            self.command()
        );
        if self.consented(&question) {
            return self.install().await;
        }
        self.system.say(&format!(
            "using vibey {}; this package expects {} or newer",
            found.version, self.version
        ));
        Ok(found)
    }

    fn older(&self, version: &str) -> bool {
        let numbers = |text: &str| -> Vec<u64> { text.split('.').map(|part| part.parse().unwrap_or(0)).collect() };
        numbers(version) < numbers(&self.version)
    }
}
