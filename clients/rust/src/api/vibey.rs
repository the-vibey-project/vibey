use std::sync::Arc;
use std::time::Duration;

use serde::Serialize;
use serde::de::DeserializeOwned;

use super::gate::Gate;
use super::interfaces::vibey_interface::VibeyInterface;
use super::projects::Projects;
use crate::Error;
use crate::engine::engine::Engine;
use crate::hub::hub_discovery::HubDiscovery;
use crate::hub::interfaces::hub_discovery_interface::HubDiscoveryInterface;
use crate::hub::interfaces::transport_interface::TransportInterface;
use crate::hub::operation::{CallOptions, Operation};
use crate::hub::token_file::TokenFile;
use crate::hub::transport::Transport;
use crate::types;

/// vibey, through the hub on this computer, holding the agent token's scopes and no more.
pub struct Vibey {
    transport: Arc<Transport>,
    engine: Engine,
}

impl Vibey {
    /// Finds the hub through the engine; `start_hub` runs `vibey hub start` if needed.
    pub async fn connect(start_hub: bool) -> Result<Self, Error> {
        let engine = Engine::new();
        let hub = HubDiscovery::new(&engine).find(start_hub).await?;
        let token = TokenFile::new(hub.agent_token_file);
        let transport = Transport::new(&hub.url, token, hub.certificate.as_deref(), Duration::from_secs(120))?;
        Ok(Self::new(transport, engine))
    }

    pub fn new(transport: Transport, engine: Engine) -> Self {
        Self {
            transport: Arc::new(transport),
            engine,
        }
    }

    async fn get<T: DeserializeOwned>(&self, operation: Operation) -> Result<T, Error> {
        self.transport.call(operation, CallOptions::default()).await
    }

    async fn post<T: DeserializeOwned>(&self, operation: Operation, body: &impl Serialize) -> Result<T, Error> {
        let body = serde_json::to_value(body).map_err(|error| Error::Config(error.to_string()))?;
        let options = CallOptions {
            body: Some(body),
            ..CallOptions::default()
        };
        self.transport.call(operation, options).await
    }
}

impl VibeyInterface for Vibey {
    fn engine(&self) -> &Engine {
        &self.engine
    }

    fn projects(&self) -> Projects {
        Projects::new(Arc::clone(&self.transport))
    }

    async fn gates(&self) -> Result<Vec<Gate>, Error> {
        let list: types::GateList = self.get(Operation::ListGates).await?;
        Ok(list
            .gates
            .into_iter()
            .map(|summary| Gate::new(Arc::clone(&self.transport), summary))
            .collect())
    }

    async fn live(&self) -> Result<types::Health, Error> {
        self.get(Operation::HealthLive).await
    }

    async fn ready(&self) -> Result<types::Health, Error> {
        self.get(Operation::HealthReady).await
    }

    async fn doctor(&self) -> Result<types::DoctorReport, Error> {
        self.get(Operation::RunDoctor).await
    }

    async fn loops(&self) -> Result<types::Loops, Error> {
        self.get(Operation::ListLoops).await
    }

    async fn lanes(&self) -> Result<types::LaneList, Error> {
        self.get(Operation::ListLanes).await
    }

    async fn tail_lane(&self, path: &str, after: Option<u64>) -> Result<types::LaneTail, Error> {
        let mut query = vec![("path", path.to_owned())];
        query.extend(after.map(|after| ("after", after.to_string())));
        let options = CallOptions {
            query,
            ..CallOptions::default()
        };
        self.transport.call(Operation::TailLane, options).await
    }

    async fn chat(&self, body: &types::ChatMessageBody) -> Result<types::ChatReply, Error> {
        self.post(Operation::SendChatMessage, body).await
    }

    async fn search_web(&self, body: &types::WebSearchBody) -> Result<types::WebSearchResults, Error> {
        self.post(Operation::SearchWeb, body).await
    }

    async fn fetch_web_page(&self, body: &types::WebFetchBody) -> Result<types::WebPage, Error> {
        self.post(Operation::FetchWebPage, body).await
    }
}
