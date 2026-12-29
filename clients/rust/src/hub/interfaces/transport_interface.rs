use serde::de::DeserializeOwned;

use crate::Error;
use crate::hub::operation::{CallOptions, Operation};

#[allow(async_fn_in_trait)]
pub trait TransportInterface {
    async fn call<T: DeserializeOwned>(&self, operation: Operation, options: CallOptions<'_>) -> Result<T, Error>;
}
