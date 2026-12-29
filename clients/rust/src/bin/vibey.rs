#[tokio::main(flavor = "current_thread")]
async fn main() {
    std::process::exit(vibey_engine::engine::launcher::Launcher::main().await);
}
