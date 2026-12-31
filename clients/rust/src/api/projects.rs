use std::sync::Arc;

use serde_json::json;

use super::interfaces::projects_interface::ProjectsInterface;
use super::project::Project;
use crate::Error;
use crate::hub::interfaces::transport_interface::TransportInterface;
use crate::hub::operation::{CallOptions, Operation};
use crate::hub::transport::Transport;
use crate::types::{CreatedProject, ProjectList, ProjectListItem, ProjectStartBody};

pub struct Projects {
    transport: Arc<Transport>,
}

impl Projects {
    pub fn new(transport: Arc<Transport>) -> Self {
        Self { transport }
    }
}

impl ProjectsInterface for Projects {
    async fn list(&self) -> Result<Vec<ProjectListItem>, Error> {
        let list: ProjectList = self
            .transport
            .call(Operation::ListProjects, CallOptions::default())
            .await?;
        Ok(list.0)
    }

    fn get(&self, project_id: &str) -> Project {
        Project::new(Arc::clone(&self.transport), project_id.to_owned())
    }

    async fn create(&self, name: &str, intake: &str) -> Result<Project, Error> {
        self.create_from(json!({ "name": name, "intake": intake })).await
    }

    async fn create_with(&self, body: &ProjectStartBody) -> Result<Project, Error> {
        self.create_from(json!(body)).await
    }
}

impl Projects {
    async fn create_from(&self, body: serde_json::Value) -> Result<Project, Error> {
        let body = Some(body);
        let options = CallOptions {
            body,
            ..CallOptions::default()
        };
        let created: CreatedProject = self.transport.call(Operation::CreateProject, options).await?;
        Ok(self.get(&created.project_id))
    }
}
