---
description: Start vibey projects, answer their questions and follow their progress from a Rust program or desktop application, with no Python to write.
---

# Use vibey from Rust

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** The `vibey-engine` crate gives a Rust program the `vibey` command and a typed async
> client. Add it, set one folder, and a short program starts a project and answers its questions. It is
> **not on crates.io yet**, so step 1 takes it from GitHub. Allow about 10 minutes, plus
> [installing vibey](install.md) if you have not.

This page is for Rust and desktop developers. You need a **Rust toolchain with the 2024 edition** (1.85 or
newer) on macOS or Linux, PostgreSQL 14 or newer, and Claude Code signed in.

## How it works

vibey's engine is a Python program with a local service, the **hub**. The crate finds the engine, asks it
where the hub is, and calls the hub's API. It holds no vibey logic, so your program gets the same
behaviour as `vibey` in a terminal.

It presents the hub's **agent token**, which may look, answer questions that cost nothing, and start or
pause work. Building runs your coding engine, Claude Code by default, and uses that account. **There is no
spending cap until you set one**: `vibey budget set --max-cycle-dollars 10`.

## Do it

1. **Get the crate.** In your `Cargo.toml`:

   ```toml
   [dependencies]
   vibey-engine = { git = "https://github.com/the-vibey-project/vibey", default-features = false }
   serde_json = "1"
   tokio = { version = "1", features = ["macros", "rt-multi-thread"] }
   ```

   Once it is published, `version = "1"` replaces `git`. For the command as well:

   ```bash
   cargo install --git https://github.com/the-vibey-project/vibey vibey-engine
   ```

   Check it with `vibey doctor`. If you have no engine, it shows the install command and asks first. You
   should see one line per check.

2. **Say where projects live.** Your program sends a name, and the hub chooses the folder. Add this to
   your own `vibey.toml`, or create it: `~/Library/Application Support/vibey/vibey.toml` on macOS,
   `~/.config/vibey/vibey.toml` on Linux.

   ```toml
   [hub]
   projects_root = "~/vibey-projects"
   ```

   A hub that is already running reads it after `vibey hub stop && vibey hub start`.

3. **Write the program.** In `src/main.rs`:

   ```rust
   use serde_json::json;
   use vibey_engine::prelude::*;

   #[tokio::main]
   async fn main() -> Result<(), Error> {
       let vibey = Vibey::connect(true).await?;
       let project = vibey
           .projects()
           .create("greeter", "A command-line program that greets a person by name.")
           .await?;
       println!("started {}", project.id());

       let mut events = project.events(0, true);
       while let Some(event) = events.next().await? {
           println!("{} {} {}", event.seq, event.phase, event.kind);
           for gate in project.gates().await? {
               println!("{}", gate.summary().prompt);
               if gate.summary().kind != "question" {
                   continue;
               }
               let answer = json!({"accept_defaults": true}).as_object().cloned().unwrap_or_default();
               match gate.answer(answer).await {
                   Err(Error::SpendNeedsHost { command, .. }) => println!("Answer this one yourself: {command}"),
                   other => drop(other?),
               }
           }
       }
       Ok(())
   }
   ```

4. **Run it.**

   ```bash
   cargo run
   ```

   You should see the project's id, then a line for each thing that happens. It accepts every suggested
   answer; show `prompt` to a person instead when the answers matter. Press **Ctrl+C** to stop watching:
   the project carries on.

5. **Accept the design.** Nothing is built until someone does. When no question is left:

   ```bash
   vibey design accept PROJECT_ID --no-visual
   ```

   From code, that is `vibey.engine().run(&["design", "accept", project.id(), "--no-visual"]).await?`.

## The details

### Answering a gate

A gate is a question that waits for an answer. `gate.answer()` takes the object vibey expects for its kind:

| Gate | Answer |
|---|---|
| A design interview (`question`), every suggested answer | `{"accept_defaults": true}` |
| A design interview, specific answers | `{"answers": {"QUESTION_ID": "answer"}}` |
| A review (`approval`) | `{"verdict": "accept"}`, or `{"verdict": "changes", "feedback": "..."}` |
| A choice (`choice`) | `{"choice": "OPTION"}`, one of the gate's `options` |

[`vibey gates`](../reference/cli.md#vibey-gates-project_id) lists the rest. An interview reads only the
first two shapes: any other answer counts as leaving every question unanswered.

### Following a project

`project.events(after, follow)` reads the ledger in order. With `follow` false, `next()` returns `None` once
caught up. To carry on after a restart, save the last `seq` and pass it as `after`: nothing is skipped or
repeated. For one plain-words summary, use `project.digest().await?.text`.

### Errors

Every call returns `vibey_engine::Error`:

| Variant | When |
|---|---|
| `SpendNeedsHost { command, .. }` | The gate spends money; `command` is what to run |
| `Refused { status, detail }` | The hub refused the call |
| `Unreachable`, `HubDown` | The hub did not answer, or is not running |
| `Config` | The computer is not set up; nothing was sent |
| `Command { code, .. }` | A `vibey` or uv command failed |

### In a desktop application

The methods are async and need a Tokio runtime. Keep the client on a background task and send your window
plain data. If the application has no terminal, install the engine beforehand or set
`VIBEY_ENGINE_INSTALL=yes` after asking the person yourself: the library never installs one silently.

### What it cannot do

- **Spend money.** A gate that spends, and the "deploy or stay local" choice, belong to the person at the
  computer. The error carries the `vibey answer` command to run.
- **Move work up the queue or raise a cap.** The agent token does not hold those permissions, so the hub
  answers HTTP 403.
- **Pair devices, or use workflows, ACP sessions or metrics.** These are not in this version.
- **Reach another computer.** It talks to the hub on this one only.

The [hub API](../reference/hub-api.md) page lists every scope and route.

## When it goes wrong

| What you see | What it means | What to do |
|---|---|---|
| Exit code 78 and an install command | No engine is installed, and there is no terminal to ask on. | Run `vibey doctor` in a terminal and say yes, or set `VIBEY_ENGINE_INSTALL=yes`. |
| `the hub is stopped` | Nothing is serving on this computer. | `vibey hub start`, or let the program start it as step 3 does. |
| `the hub did not start` | Usually `VIBEY_PG_URL` is not set where the program runs. | `vibey doctor` names what is missing ([Install](install.md#read-what-vibey-doctor-says)). |
| Creating a project is refused | `[hub] projects_root` is empty, or the hub started before you set it. | Do step 2, then `vibey hub stop && vibey hub start`. |
| The project stays in DESIGN | It is waiting for an answer, or for you to accept the design. | `vibey gates`, then `vibey design accept PROJECT_ID --no-visual`. |
| `no method named create` (or `list`, `answer`, ...) | The methods come from traits. | `use vibey_engine::prelude::*;` |

## Where next

- [Install](install.md): PostgreSQL, the database and the rest of what the engine needs.
- [Drive a project from anywhere](drive-a-project.md): what happens after the design is accepted.
- [Hub API](../reference/hub-api.md): every operation and field, for all the clients.
- [Use vibey from C or C++](use-from-c-and-cpp.md): the same client, for another language.

## Say it in one line

`Vibey::connect()`, `projects().create()` and `gate.answer()` run vibey from Rust; a person still accepts
the design and pays the bill.
