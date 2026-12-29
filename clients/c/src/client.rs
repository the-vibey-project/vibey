use std::sync::Arc;

use crate::session::Session;

/// A connection to the hub on this computer. Any thread may use it; free it with
/// `vibey_client_free`.
pub struct Client {
    pub(crate) session: Arc<Session>,
}
