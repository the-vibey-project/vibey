use crate::Error;
use crate::api::event_feed::EventFeed;
use crate::api::gate::Gate;
use crate::types;

#[allow(async_fn_in_trait)]
pub trait ProjectInterface {
    fn id(&self) -> &str;
    async fn status(&self) -> Result<types::ProjectStatus, Error>;
    async fn digest(&self) -> Result<types::Digest, Error>;
    async fn budget(&self) -> Result<types::Budget, Error>;
    async fn queue(&self) -> Result<types::Queue, Error>;
    async fn bump(&self, job_id: &str) -> Result<types::Bump, Error>;
    async fn search_ledger(&self, filter: &[(&str, &str)]) -> Result<types::LedgerSearch, Error>;
    /// Events after `after` (0 is the start); `follow` keeps waiting for more.
    fn events(&self, after: i64, follow: bool) -> EventFeed;
    async fn gates(&self) -> Result<Vec<Gate>, Error>;
    async fn inputs(&self) -> Result<types::RunInputList, Error>;
    async fn add_input(&self, text: &str, name: Option<&str>) -> Result<types::RunInput, Error>;
    /// Skips the rest of DESIGN: coding starts at once. Only when the person asks for that.
    async fn skip_design(&self, body: &types::ProjectBuildBody) -> Result<types::Message, Error>;
    async fn start_work(&self) -> Result<types::Message, Error>;
    async fn pause_work(&self) -> Result<types::Message, Error>;
    /// What abandoning would do; nothing changes.
    async fn preview_abandon(&self, reason: &str) -> Result<types::Abandonment, Error>;
    /// Abandons the project. This cannot be undone.
    async fn abandon(&self, reason: &str) -> Result<types::Abandonment, Error>;
}
