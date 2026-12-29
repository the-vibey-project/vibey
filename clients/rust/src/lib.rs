//! Run vibey and build on it from Rust.
//!
//! The crate holds no engine logic: the engine is the Python package of the same name and
//! version, and this is the command that finds or installs it and a typed client of its hub.
//!
//! ```no_run
//! use vibey_engine::prelude::*;
//!
//! # async fn example() -> Result<(), vibey_engine::Error> {
//! let vibey = Vibey::connect(true).await?;
//! for project in vibey.projects().list().await? {
//!     println!("{} {}", project.name, project.phase);
//! }
//! # Ok(())
//! # }
//! ```

/// The README's examples are compiled by `cargo test`.
#[cfg(doctest)]
#[doc = include_str!("../README.md")]
struct Readme;

pub mod api;
pub mod engine;
mod error;
mod generated;
pub mod hub;

pub use api::{event_feed::EventFeed, gate::Gate, project::Project, projects::Projects, vibey::Vibey};
pub use engine::engine::Engine;
pub use error::Error;
/// The hub's request and response types, generated from its OpenAPI document.
pub use generated::hub_api as types;

/// The types and the traits that carry their methods.
pub mod prelude {
    pub use crate::api::interfaces::event_feed_interface::EventFeedInterface;
    pub use crate::api::interfaces::gate_interface::GateInterface;
    pub use crate::api::interfaces::project_interface::ProjectInterface;
    pub use crate::api::interfaces::projects_interface::ProjectsInterface;
    pub use crate::api::interfaces::vibey_interface::VibeyInterface;
    pub use crate::engine::interfaces::engine_interface::EngineInterface;
    pub use crate::{Engine, Error, EventFeed, Gate, Project, Projects, Vibey};
}
