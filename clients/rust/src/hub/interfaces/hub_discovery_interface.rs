use std::path::PathBuf;

use crate::Error;

#[derive(Debug, Clone)]
pub struct HubAddress {
    pub url: String,
    pub certificate: Option<PathBuf>,
    pub agent_token_file: PathBuf,
}

/// Where the engine says its hub is.
#[allow(async_fn_in_trait)]
pub trait HubDiscoveryInterface {
    async fn find(&self, start_hub: bool) -> Result<HubAddress, Error>;
}
