use std::sync::Arc;

use serde_json::{Map, Value, json};

use super::interfaces::gate_interface::GateInterface;
use crate::Error;
use crate::hub::interfaces::transport_interface::TransportInterface;
use crate::hub::operation::{CallOptions, Operation};
use crate::hub::transport::Transport;
use crate::types::{GateAnswer, GateListGatesItem};

pub struct Gate {
    transport: Arc<Transport>,
    summary: GateListGatesItem,
}

impl Gate {
    pub fn new(transport: Arc<Transport>, summary: GateListGatesItem) -> Self {
        Self { transport, summary }
    }
}

impl GateInterface for Gate {
    fn summary(&self) -> &GateListGatesItem {
        &self.summary
    }

    /// The rule of the hub's `HubScopePolicy.action_for_gate`.
    fn spends(&self) -> bool {
        let GateListGatesItem { kind, options, .. } = &self.summary;
        let opt_in = options.len() == 2
            && options.iter().any(|option| option == "local_only")
            && options.iter().any(|option| option == "deploy");
        kind == "budget_exhausted" || kind.starts_with("deploy_") || opt_in
    }

    async fn answer(&self, answer: Map<String, Value>) -> Result<GateAnswer, Error> {
        self.answer_as(answer, &uuid::Uuid::new_v4().to_string()).await
    }

    async fn answer_as(&self, answer: Map<String, Value>, request_id: &str) -> Result<GateAnswer, Error> {
        let gate_id = self.summary.gate_id.as_str();
        let options = CallOptions {
            path: &[("gate_id", gate_id)],
            body: Some(json!({ "answer": answer, "request_id": request_id })),
            repeatable: true,
            ..CallOptions::default()
        };
        self.transport
            .call(Operation::AnswerGate, options)
            .await
            .map_err(|error| match error {
                Error::Refused { status: 403, .. } if self.spends() => Error::SpendNeedsHost {
                    gate_id: gate_id.to_owned(),
                    command: format!("vibey answer {gate_id}"),
                },
                other => other,
            })
    }
}
