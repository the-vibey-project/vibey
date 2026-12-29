use std::path::PathBuf;

use crate::Error;

#[allow(async_fn_in_trait)]
pub trait UvProviderInterface {
    /// The machine's own uv, else the one downloaded before.
    fn find(&self) -> Option<PathBuf>;
    fn target(&self) -> Result<String, Error>;
    async fn download(&self) -> Result<PathBuf, Error>;
}
