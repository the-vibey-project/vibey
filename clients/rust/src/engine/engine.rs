use std::path::PathBuf;
use std::sync::Arc;

use tokio::sync::OnceCell;

use super::engine_installer::EngineInstaller;
use super::interfaces::engine_installer_interface::EngineInstallerInterface;
use super::interfaces::engine_interface::EngineInterface;
use super::interfaces::system_interface::{Captured, SystemInterface};
use super::native_system::NativeSystem;
use crate::Error;

/// The installed Python engine.
pub struct Engine<S = NativeSystem> {
    system: Arc<S>,
    installer: EngineInstaller<S>,
    path: OnceCell<PathBuf>,
}

impl Engine<NativeSystem> {
    pub fn new() -> Self {
        Self::on(Arc::new(NativeSystem), None)
    }
}

impl Default for Engine<NativeSystem> {
    fn default() -> Self {
        Self::new()
    }
}

impl<S: SystemInterface> Engine<S> {
    /// `own` is this launcher's real path, when this process is one.
    pub fn on(system: Arc<S>, own: Option<PathBuf>) -> Self {
        Self {
            installer: EngineInstaller::new(Arc::clone(&system), own, env!("CARGO_PKG_VERSION")),
            system,
            path: OnceCell::new(),
        }
    }
}

impl<S: SystemInterface> EngineInterface for Engine<S> {
    async fn path(&self) -> Result<PathBuf, Error> {
        let found = self
            .path
            .get_or_try_init(|| async { self.installer.ensure().await.map(|found| found.path) });
        found.await.cloned()
    }

    async fn run(&self, args: &[&str]) -> Result<Captured, Error> {
        let path = self.path().await?;
        Ok(self.system.capture(&path, args, &[]).await)
    }
}
