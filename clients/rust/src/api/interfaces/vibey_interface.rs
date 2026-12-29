use crate::Error;
use crate::api::gate::Gate;
use crate::api::projects::Projects;
use crate::engine::engine::Engine;
use crate::types;

#[allow(async_fn_in_trait)]
pub trait VibeyInterface {
    fn engine(&self) -> &Engine;
    fn projects(&self) -> Projects;
    async fn gates(&self) -> Result<Vec<Gate>, Error>;
    async fn live(&self) -> Result<types::Health, Error>;
    async fn ready(&self) -> Result<types::Health, Error>;
    async fn doctor(&self) -> Result<types::DoctorReport, Error>;
    async fn loops(&self) -> Result<types::Loops, Error>;
    async fn lanes(&self) -> Result<types::LaneList, Error>;
    async fn tail_lane(&self, path: &str, after: Option<u64>) -> Result<types::LaneTail, Error>;
    async fn chat(&self, body: &types::ChatMessageBody) -> Result<types::ChatReply, Error>;
    async fn search_web(&self, body: &types::WebSearchBody) -> Result<types::WebSearchResults, Error>;
    async fn fetch_web_page(&self, body: &types::WebFetchBody) -> Result<types::WebPage, Error>;
}
