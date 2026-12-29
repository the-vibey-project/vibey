use crate::Error;
use crate::types::LedgerPageEventsItem;

/// The ledger in order.
#[allow(async_fn_in_trait)]
pub trait EventFeedInterface {
    /// The next event; none once caught up and not following.
    async fn next(&mut self) -> Result<Option<LedgerPageEventsItem>, Error>;
}
