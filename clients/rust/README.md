# vibey-engine for Rust

Run [vibey](https://the-vibey-project.github.io/vibey/) and build on it from Rust, without writing
Python. This crate holds the `vibey` command and a typed client of vibey's local hub. It holds no
engine logic: the engine is the Python package of the same name and version, which this crate
installs with [uv](https://docs.astral.sh/uv/) after asking.

> Not published to crates.io yet.

## What you still need

- **PostgreSQL 14 or newer.** vibey's queue lives there.
- **An engine CLI**, by default [Claude Code](https://claude.com/claude-code), signed in.
- **A first-time setup**: the database DSNs, `vibey migrate`, and a message broker or
  `VIBEY_SURFACES_TRANSPORT=direct`. `vibey doctor` says what is missing.
- **macOS or Linux** (Windows only through WSL).

## The command

```bash
cargo install vibey-engine
```

```bash
vibey doctor
```

It runs the `vibey` you already have. If you have none, it shows the `uv tool install` command and
asks. Without a terminal it installs only when `VIBEY_ENGINE_INSTALL=yes`, and otherwise exits 78.
If uv is missing too, it downloads one pinned uv release and checks its SHA-256 first.
`VIBEY_ENGINE_BIN` names an engine to use instead.

## The library

[The guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/use-from-rust.md) goes step by step, and lists the answer each gate takes.

```toml
[dependencies]
vibey-engine = { version = "1", default-features = false }
```

```rust,no_run
use vibey_engine::prelude::*;

async fn example() -> Result<(), Error> {
    let vibey = Vibey::connect(true).await?;
    let project = vibey.projects().create("greeter", "A CLI that greets.").await?;

    for gate in project.gates().await? {
        if gate.summary().kind != "question" {
            continue; // a review or a choice takes another answer
        }
        let answer = [("accept_defaults".to_owned(), true.into())].into_iter().collect();
        match gate.answer(answer).await {
            Err(Error::SpendNeedsHost { command, .. }) => println!("Run this on the computer: {command}"),
            other => drop(other?),
        }
    }

    let mut events = project.events(0, false);
    while let Some(event) = events.next().await? {
        println!("{} {}", event.seq, event.kind);
    }

    // Whatever the hub does not carry is the command line's.
    vibey.engine().run(&["design", "accept", project.id(), "--no-visual"]).await?;
    Ok(())
}
```

The methods come from traits, which `prelude` brings in. The library needs a Tokio runtime.

Creating a project needs `[hub] projects_root`: the computer chooses the folder. The hub reads it from
your own `vibey.toml`, not a project's: `~/Library/Application Support/vibey/` on macOS,
`~/.config/vibey/` on Linux.

```toml
[hub]
projects_root = "~/vibey-projects"
```

## What it can and cannot do

The client presents the hub's agent token. It can look, answer, and start and pause work. It cannot
answer a gate that spends money, raise a cap, or pair devices. It calls the hub on this computer's
loopback address only. Pairing, workflows, ACP sessions and metrics are not in this version.

## Developing

```bash
cargo test
```

After `docs/reference/hub-api.json` changes, regenerate the types:

```bash
cargo run --manifest-path generator/Cargo.toml
```

## Governance and licence

MIT. The project is run under its published
[doctrines](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/doctrines.md) and
[constitution](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/constitution.md).
