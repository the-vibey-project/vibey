use std::ffi::OsString;
use std::os::unix::process::CommandExt;
use std::sync::Arc;

use super::engine::Engine;
use super::engine_locator::PROBE;
use super::interfaces::engine_interface::EngineInterface;
use super::interfaces::launcher_interface::LauncherInterface;
use super::native_system::NativeSystem;

/// Finds or installs the engine and becomes it.
pub struct Launcher {
    engine: Engine,
}

impl Launcher {
    pub fn new(engine: Engine) -> Self {
        Self { engine }
    }

    /// The `vibey` binary's whole work.
    pub async fn main() -> i32 {
        // Another launcher is asking whether this is an engine: it is not.
        if std::env::var_os(PROBE).is_some() {
            return 1;
        }
        let own = std::env::current_exe().and_then(|path| path.canonicalize()).ok();
        let launcher = Self::new(Engine::on(Arc::new(NativeSystem), own));
        launcher.run(std::env::args_os().skip(1).collect()).await
    }
}

impl LauncherInterface for Launcher {
    async fn run(&self, args: Vec<OsString>) -> i32 {
        match self.engine.path().await {
            Ok(path) => {
                // `exec` returns only on failure: the engine's own exit code is the process's.
                let error = std::process::Command::new(&path).args(args).exec();
                eprintln!("vibey: could not run {}: {error}", path.display());
                127
            }
            Err(error) => {
                eprintln!("vibey: {error}");
                error.exit_code()
            }
        }
    }
}
