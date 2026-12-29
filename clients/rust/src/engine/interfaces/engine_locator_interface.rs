use std::path::{Path, PathBuf};

use crate::Error;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FoundEngine {
    pub path: PathBuf,
    pub version: String,
}

#[allow(async_fn_in_trait)]
pub trait EngineLocatorInterface {
    async fn find(&self) -> Result<Option<FoundEngine>, Error>;
    /// The engine uv installed, when its bin directory is not on `PATH`.
    async fn installed(&self) -> Option<FoundEngine>;
    async fn probe(&self, path: &Path) -> Option<FoundEngine>;
}
