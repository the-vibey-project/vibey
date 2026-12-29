use serde_json::{Map, Value};

use crate::Error;
use crate::types::{GateAnswer, GateListGatesItem};

/// One open gate.
#[allow(async_fn_in_trait)]
pub trait GateInterface {
    fn summary(&self) -> &GateListGatesItem;
    /// Whether answering it spends money; the hub enforces it either way.
    fn spends(&self) -> bool;
    async fn answer(&self, answer: Map<String, Value>) -> Result<GateAnswer, Error>;
    /// The same, under a request id of your own, so your retry is a no-op.
    async fn answer_as(&self, answer: Map<String, Value>, request_id: &str) -> Result<GateAnswer, Error>;
}
