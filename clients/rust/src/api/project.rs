use std::sync::Arc;

use serde::de::DeserializeOwned;
use serde_json::{Value, json};

use super::event_feed::EventFeed;
use super::gate::Gate;
use super::interfaces::project_interface::ProjectInterface;
use crate::Error;
use crate::hub::interfaces::transport_interface::TransportInterface;
use crate::hub::operation::{CallOptions, Operation};
use crate::hub::transport::Transport;
use crate::types;

pub struct Project {
    transport: Arc<Transport>,
    id: String,
}

impl Project {
    pub fn new(transport: Arc<Transport>, id: String) -> Self {
        Self { transport, id }
    }

    async fn call<T: DeserializeOwned>(
        &self,
        operation: Operation,
        query: Vec<(&str, String)>,
        body: Option<Value>,
    ) -> Result<T, Error> {
        let options = CallOptions {
            path: &[("project_id", &self.id)],
            query,
            body,
            repeatable: false,
        };
        self.transport.call(operation, options).await
    }
}

impl ProjectInterface for Project {
    fn id(&self) -> &str {
        &self.id
    }

    async fn status(&self) -> Result<types::ProjectStatus, Error> {
        self.call(Operation::GetProjectStatus, Vec::new(), None).await
    }

    async fn digest(&self) -> Result<types::Digest, Error> {
        let options = CallOptions {
            query: vec![("project_id", self.id.clone())],
            ..CallOptions::default()
        };
        self.transport.call(Operation::GetDigest, options).await
    }

    async fn budget(&self) -> Result<types::Budget, Error> {
        self.call(Operation::GetBudget, Vec::new(), None).await
    }

    async fn queue(&self) -> Result<types::Queue, Error> {
        self.call(Operation::ListQueue, Vec::new(), None).await
    }

    async fn bump(&self, job_id: &str) -> Result<types::Bump, Error> {
        let path = [("project_id", self.id.as_str()), ("job_id", job_id)];
        let options = CallOptions {
            path: &path,
            ..CallOptions::default()
        };
        self.transport.call(Operation::BumpJob, options).await
    }

    async fn search_ledger(&self, filter: &[(&str, &str)]) -> Result<types::LedgerSearch, Error> {
        let query = filter
            .iter()
            .map(|(name, value)| (*name, (*value).to_owned()))
            .collect();
        self.call(Operation::SearchLedger, query, None).await
    }

    fn events(&self, after: i64, follow: bool) -> EventFeed {
        EventFeed::new(Arc::clone(&self.transport), self.id.clone(), after, follow)
    }

    async fn gates(&self) -> Result<Vec<Gate>, Error> {
        let options = CallOptions {
            query: vec![("project_id", self.id.clone())],
            ..CallOptions::default()
        };
        let list: types::GateList = self.transport.call(Operation::ListGates, options).await?;
        Ok(list
            .gates
            .into_iter()
            .map(|summary| Gate::new(Arc::clone(&self.transport), summary))
            .collect())
    }

    async fn inputs(&self) -> Result<types::RunInputList, Error> {
        self.call(Operation::ListInputs, Vec::new(), None).await
    }

    async fn add_input(&self, text: &str, name: Option<&str>) -> Result<types::RunInput, Error> {
        let mut body = json!({ "text": text });
        if let Some(name) = name {
            body["name"] = json!(name);
        }
        self.call(Operation::AddInput, Vec::new(), Some(body)).await
    }

    async fn skip_design(&self, body: &types::ProjectBuildBody) -> Result<types::Message, Error> {
        self.call(Operation::SkipDesign, Vec::new(), Some(json!(body))).await
    }

    async fn start_work(&self) -> Result<types::Message, Error> {
        self.call(Operation::StartWork, Vec::new(), None).await
    }

    async fn pause_work(&self) -> Result<types::Message, Error> {
        self.call(Operation::PauseWork, Vec::new(), None).await
    }

    async fn preview_abandon(&self, reason: &str) -> Result<types::Abandonment, Error> {
        let body = json!({ "reason": reason, "dry_run": true });
        self.call(Operation::AbandonProject, Vec::new(), Some(body)).await
    }

    async fn abandon(&self, reason: &str) -> Result<types::Abandonment, Error> {
        let body = json!({ "reason": reason, "dry_run": false });
        self.call(Operation::AbandonProject, Vec::new(), Some(body)).await
    }
}
