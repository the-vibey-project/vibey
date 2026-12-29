use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Duration;

use serde_json::{Map, Value};
use tokio::runtime::Runtime;
use vibey_engine::engine::interfaces::system_interface::Captured;
use vibey_engine::hub::hub_discovery::HubDiscovery;
use vibey_engine::hub::interfaces::hub_discovery_interface::HubDiscoveryInterface;
use vibey_engine::hub::interfaces::transport_interface::TransportInterface;
use vibey_engine::hub::operation::{CallOptions, Operation};
use vibey_engine::hub::token_file::TokenFile;
use vibey_engine::hub::transport::Transport;
use vibey_engine::prelude::*;
use vibey_engine::types::GateList;

use crate::failure::Failure;
use crate::status::vibey_status;

/// A connected client and the runtime its blocking calls wait on.
pub struct Session {
    runtime: Runtime,
    transport: Arc<Transport>,
    engine: Engine,
}

impl Session {
    fn runtime() -> Result<Runtime, Failure> {
        let built = tokio::runtime::Builder::new_current_thread().enable_all().build();
        built.map_err(|error| Failure::new(vibey_status::VIBEY_ERROR_INTERNAL, &error.to_string()))
    }

    fn transport(url: &str, token_file: PathBuf, certificate: Option<&Path>) -> Result<Arc<Transport>, Failure> {
        let token = TokenFile::new(token_file);
        Ok(Arc::new(Transport::new(
            url,
            token,
            certificate,
            Duration::from_secs(120),
        )?))
    }

    pub(crate) fn connect(start_hub: bool) -> Result<Self, Failure> {
        let runtime = Self::runtime()?;
        let engine = Engine::new();
        let hub = runtime.block_on(HubDiscovery::new(&engine).find(start_hub))?;
        let transport = Self::transport(&hub.url, hub.agent_token_file, hub.certificate.as_deref())?;
        Ok(Self {
            runtime,
            transport,
            engine,
        })
    }

    pub(crate) fn connect_to(url: &str, token_file: &str, certificate: Option<&str>) -> Result<Self, Failure> {
        let transport = Self::transport(url, token_file.into(), certificate.map(Path::new))?;
        Ok(Self {
            runtime: Self::runtime()?,
            transport,
            engine: Engine::new(),
        })
    }

    /// `arguments` holds path and query values by name, and the request's `body`.
    pub(crate) fn call(&self, name: &str, mut arguments: Map<String, Value>) -> Result<Value, Failure> {
        let operation = Operation::ALL.iter().find(|operation| operation.describe().0 == name);
        let Some(operation) = operation else {
            return Err(Failure::argument(&format!("no such operation: {name}")));
        };
        let body = arguments.remove("body");
        if *operation == Operation::AnswerGate {
            return Err(Failure::argument("answer a gate with vibey_answer_gate"));
        }
        if *operation == Operation::AbandonProject && !body.as_ref().is_some_and(|body| body["dry_run"].is_boolean()) {
            return Err(Failure::argument(
                "abandoning cannot be undone: say body.dry_run, true or false",
            ));
        }
        let mut values = Vec::new();
        for (key, value) in &arguments {
            let text = match value {
                Value::Null => continue,
                Value::String(text) => text.clone(),
                Value::Number(_) | Value::Bool(_) => value.to_string(),
                _ => return Err(Failure::argument(&format!("{key} must be text, a number or a boolean"))),
            };
            values.push((key.as_str(), text));
        }
        let template = operation.describe().2;
        let in_path = |key: &str| template.contains(&format!("{{{key}}}"));
        let path: Vec<(&str, &str)> = values
            .iter()
            .filter(|(key, _)| in_path(key))
            .map(|(key, text)| (*key, text.as_str()))
            .collect();
        let query = values.iter().filter(|(key, _)| !in_path(key)).cloned().collect();
        let options = CallOptions {
            path: &path,
            query,
            body,
            repeatable: false,
        };
        Ok(self.runtime.block_on(self.transport.call(*operation, options))?)
    }

    pub(crate) fn answer_gate(
        &self,
        gate_id: &str,
        answer: Map<String, Value>,
        id: Option<&str>,
    ) -> Result<Value, Failure> {
        let answered = self.runtime.block_on(async {
            let list: GateList = self
                .transport
                .call(Operation::ListGates, CallOptions::default())
                .await?;
            let Some(summary) = list.gates.into_iter().find(|gate| gate.gate_id == gate_id) else {
                // Not open: the hub says why, or replays the answer this request id already gave.
                let options = CallOptions {
                    path: &[("gate_id", gate_id)],
                    body: Some(serde_json::json!({ "answer": answer, "request_id": id })),
                    repeatable: id.is_some(),
                    ..CallOptions::default()
                };
                return self.transport.call(Operation::AnswerGate, options).await;
            };
            let gate = Gate::new(Arc::clone(&self.transport), summary);
            let answered = match id {
                Some(id) => gate.answer_as(answer, id).await?,
                None => gate.answer(answer).await?,
            };
            serde_json::to_value(answered).map_err(|error| Error::Config(error.to_string()))
        });
        Ok(answered?)
    }

    pub(crate) fn feed(&self, project_id: &str, after: i64) -> EventFeed {
        EventFeed::new(Arc::clone(&self.transport), project_id.to_owned(), after, false)
    }

    pub(crate) fn next(&self, feed: &mut EventFeed) -> Result<Option<Value>, Failure> {
        let event = self.runtime.block_on(feed.next())?;
        event
            .map(serde_json::to_value)
            .transpose()
            .map_err(|error| Failure::new(vibey_status::VIBEY_ERROR_INTERNAL, &error.to_string()))
    }

    pub(crate) fn run(&self, args: &[&str]) -> Result<Captured, Failure> {
        Ok(self.runtime.block_on(self.engine.run(args))?)
    }
}
