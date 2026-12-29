use super::engine_locator_interface::FoundEngine;
use crate::Error;

#[allow(async_fn_in_trait)]
pub trait EngineInstallerInterface {
    fn command(&self) -> String;
    fn consented(&self, question: &str) -> bool;
    async fn install(&self) -> Result<FoundEngine, Error>;
    /// The engine to run: what is there, else a consented install.
    async fn ensure(&self) -> Result<FoundEngine, Error>;
    fn older(&self, version: &str) -> bool;
}
