/// The `vibey` command.
#[allow(async_fn_in_trait)]
pub trait LauncherInterface {
    /// Hands the process to the engine; returns only when it could not, with the exit code.
    async fn run(&self, args: Vec<std::ffi::OsString>) -> i32;
}
