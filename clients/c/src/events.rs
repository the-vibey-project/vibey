use std::sync::Arc;

use vibey_engine::EventFeed;

use crate::session::Session;

/// A project's ledger in order. One thread at a time may use it; free it with
/// `vibey_events_free`. It keeps its connection, so the client may be freed first.
pub struct Events {
    pub(crate) session: Arc<Session>,
    pub(crate) feed: EventFeed,
}
