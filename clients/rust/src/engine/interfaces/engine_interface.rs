use std::path::PathBuf;

use super::system_interface::Captured;
use crate::Error;

/// The installed Python engine, for the commands the hub's API does not carry.
#[allow(async_fn_in_trait)]
pub trait EngineInterface {
    async fn path(&self) -> Result<PathBuf, Error>;
    /// Runs `vibey <args>` and returns what it said.
    async fn run(&self, args: &[&str]) -> Result<Captured, Error>;
}
