use std::path::PathBuf;

use serde::Deserialize;

use super::interfaces::hub_discovery_interface::{HubAddress, HubDiscoveryInterface};
use crate::Error;
use crate::engine::interfaces::engine_interface::EngineInterface;

const API_VERSION: &str = "1";

#[derive(Deserialize)]
struct Status {
    state: String,
    url: Option<String>,
    api_version: String,
    certificate: Option<PathBuf>,
    agent_token_file: PathBuf,
}

/// Asks the engine where its hub is (`vibey hub status --json`), which checks the hub's lock.
pub struct HubDiscovery<'a, E> {
    engine: &'a E,
}

impl<'a, E: EngineInterface> HubDiscovery<'a, E> {
    pub fn new(engine: &'a E) -> Self {
        Self { engine }
    }

    async fn status(&self) -> Result<Status, Error> {
        let said = self.engine.run(&["hub", "status", "--json"]).await?;
        if matches!(said.code, 0 | 3)
            && let Ok(status) = serde_json::from_str(&said.stdout)
        {
            return Ok(status);
        }
        Err(Error::Command {
            message: format!(
                "could not ask about the hub (is the engine up to date?): {}",
                said.stderr.trim()
            ),
            code: if said.code == 0 { 1 } else { said.code },
        })
    }
}

impl<E: EngineInterface> HubDiscoveryInterface for HubDiscovery<'_, E> {
    async fn find(&self, start_hub: bool) -> Result<HubAddress, Error> {
        let mut status = self.status().await?;
        if status.state != "running" && start_hub {
            let started = self.engine.run(&["hub", "start"]).await?;
            if started.code != 0 {
                let message = format!("the hub did not start: {}", started.stderr.trim());
                return Err(Error::Command {
                    message,
                    code: started.code,
                });
            }
            status = self.status().await?;
        }
        if status.state != "running" {
            return Err(Error::HubDown(format!(
                "the hub is {}; run `vibey hub start`, or connect with start_hub",
                status.state
            )));
        }
        if status.api_version != API_VERSION {
            let found = status.api_version;
            return Err(Error::Config(format!(
                "this crate speaks hub API {API_VERSION}, not {found}"
            )));
        }
        let url = status
            .url
            .ok_or_else(|| Error::Config("the hub does not listen on this computer's loopback".into()))?;
        Ok(HubAddress {
            url,
            certificate: status.certificate,
            agent_token_file: status.agent_token_file,
        })
    }
}
