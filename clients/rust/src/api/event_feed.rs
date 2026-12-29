use std::collections::VecDeque;
use std::sync::Arc;
use std::time::Duration;

use super::interfaces::event_feed_interface::EventFeedInterface;
use crate::Error;
use crate::hub::interfaces::transport_interface::TransportInterface;
use crate::hub::operation::{CallOptions, Operation};
use crate::hub::transport::Transport;
use crate::types::{LedgerPage, LedgerPageEventsItem};

/// The ledger in order, with a `seq` cursor, so nothing is skipped or repeated.
pub struct EventFeed {
    transport: Arc<Transport>,
    project_id: String,
    cursor: i64,
    follow: bool,
    waiting: VecDeque<LedgerPageEventsItem>,
}

impl EventFeed {
    pub fn new(transport: Arc<Transport>, project_id: String, after: i64, follow: bool) -> Self {
        Self {
            transport,
            project_id,
            cursor: after,
            follow,
            waiting: VecDeque::new(),
        }
    }
}

impl EventFeedInterface for EventFeed {
    async fn next(&mut self) -> Result<Option<LedgerPageEventsItem>, Error> {
        loop {
            if let Some(event) = self.waiting.pop_front() {
                // Moved as each event is handed over, so dropping the feed loses none.
                self.cursor = event.seq;
                return Ok(Some(event));
            }
            let options = CallOptions {
                path: &[("project_id", &self.project_id)],
                query: vec![("seq", self.cursor.to_string())],
                ..CallOptions::default()
            };
            let page: LedgerPage = self.transport.call(Operation::ReadLedgerAfter, options).await?;
            if page.events.is_empty() {
                if !self.follow {
                    return Ok(None);
                }
                tokio::time::sleep(Duration::from_secs(1)).await;
            }
            self.waiting.extend(page.events);
        }
    }
}
