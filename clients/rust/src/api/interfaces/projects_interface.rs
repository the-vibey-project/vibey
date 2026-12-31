use crate::Error;
use crate::api::project::Project;
use crate::types::{ProjectListItem, ProjectStartBody};

#[allow(async_fn_in_trait)]
pub trait ProjectsInterface {
    async fn list(&self) -> Result<Vec<ProjectListItem>, Error>;
    fn get(&self, project_id: &str) -> Project;
    /// Needs `[hub] projects_root` in your `vibey.toml`: the host chooses the folder.
    async fn create(&self, name: &str, intake: &str) -> Result<Project, Error>;
    /// The same with every option: `build`, `check` or `plan` start straight in BUILD.
    async fn create_with(&self, body: &ProjectStartBody) -> Result<Project, Error>;
}
