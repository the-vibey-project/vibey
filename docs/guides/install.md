---
description: Install vibey with one command on macOS or Linux, set up what it needs by hand if you prefer, read what vibey doctor reports, and reinstall, copy or remove it, including an earlier krypton install.
---

# Install vibey, reinstall it, copy it, or remove an earlier krypton install

<!-- standard-block:install:start -->
> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** One command gets a new macOS or Linux machine ready for a first
> project, with a local model installed. Allow about 15 minutes, plus a model download of roughly
> 12 GB.
>
> ```bash
> curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh -s -- --full
> ```
>
> - **Before:** install Claude Code and log in, because vibey builds with it by default. macOS also
>   needs Homebrew.
> - **During:** each step is named before it runs. Linux asks for your sudo password.
> - **After:** copy the `export` lines it prints into your shell profile (`~/.zshrc` or `~/.bashrc`).
>   On Linux other than Arch, setting up RabbitMQ is left to you.
<!-- standard-block:install:end -->

This page is for anyone putting vibey on a Mac or a Linux computer, and for anyone connecting
it to an editor or chat assistant (`vibey connect`).
vibey is a free and open-source AI principal software engineer: a copilot for your Claude Code or
Codex session. Windows is not supported.

**Checked on** macOS (2026-11-24). The engine-only install was run end to end in a throwaway home
folder. The `--full` steps were read from the script and its tests; they were not run on a fresh
machine here.

## How it works

Without `--full`, the script installs vibey's programs and stops. With it, the script then runs
vibey's own setup commands one at a time, naming each before it starts: PostgreSQL, the database,
RabbitMQ, Ollama, the local model and the connection to your chat tools.

If a step fails, the run stops, says which one, and prints the command that does that step alone.
Running the whole installer again leaves finished steps as they are.

Some things stay yours. vibey prints the lines for your shell profile and you keep them. It never
edits `pg_hba.conf`, PostgreSQL's access rules; `vibey doctor` keeps reporting it until you have
locked it down.

## Do it

1. **Open a terminal.** On a Mac, hold **Command (⌘)**, press **Space**, type `Terminal` and
   press **Return**. On Linux, press the **Super** key, type `Terminal` and press **Enter**.

2. **Run the one command.**

   ```bash
   curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh -s -- --full
   ```

   You should see each step announced before it runs: installing `vibey-engine[hub]`, then
   "Installing and starting PostgreSQL", "Making the database, its two roles and its
   migrations", Ollama, "Pulling ... into Ollama, roughly 12 GB", and "Plugging vibey into your
   chat and IDE clients". It ends with the `vibey doctor` report, the line `vibey is installed.`
   and a list headed `Still yours to do:`.

3. **Keep the database line.** Copy the `export VIBEY_PG_URL=...` line from `Still yours to do:`
   into `~/.zshrc` (macOS) or `~/.bashrc` (most Linux), then open a new terminal. It looks like
   this, with no password in it (the passwords are in `~/.pgpass`, readable by you alone):

   ```bash
   export VIBEY_PG_URL=postgresql://vibey_app@localhost:5432/vibey
   ```

4. **Lock the database's front door.** Require `scram-sha-256` for every connection in
   PostgreSQL's `pg_hba.conf`. The exact lines are in
   [SECURITY.md, section 7](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md).
   Restart PostgreSQL afterwards.

5. **Check the result.**

   ```bash
   vibey doctor
   ```

   You should see one line per check. Read it with [the doctor table](#read-what-vibey-doctor-says)
   below: a `FAIL` on a local check needs you; a `FAIL` on a paid engine's login does not, unless
   you want that engine.

6. **Use it.** Drive vibey from Claude Code or another chat tool with
   [Use vibey from another tool](drive-from-an-llm.md), or from a terminal or an app with
   [Drive a project from anywhere](drive-a-project.md).

## The details

### What `--full` runs, in order

Each step is announced, run with no input from the pipe, and on failure stops the whole run with
the command that repeats it alone. Every step is safe to run twice.

| Step | What it runs | Skip it with | Notes |
|---|---|---|---|
| PostgreSQL | `vibey install --postgres` | `VIBEY_FULL_POSTGRES=0` | Homebrew installs and starts `postgresql@17`. `pacman`, `apt-get` and `dnf` install the distribution's own PostgreSQL through `sudo`, so it asks for your password. |
| Database | `vibey install --database` | `VIBEY_FULL_DATABASE=0` | Makes the database `vibey`, its owner role `vibey` and its application role `vibey_app`, keeps their random passwords in `~/.pgpass` (never printed), applies the migrations and prints the `export VIBEY_PG_URL=` line. A role `~/.pgpass` holds no password for, or a database another role owns, is refused rather than taken over. |
| Migrations | `vibey migrate` | `VIBEY_FULL_MIGRATE=0` | Runs only when you skipped the database step and set `VIBEY_PG_MIGRATE_URL` for a database of your own. Otherwise the database step already migrated. |
| RabbitMQ | `vibey install --rabbitmq` | `VIBEY_FULL_RABBITMQ=0` | The broker the surface lanes run on, on Arch Linux and macOS. Skipped when `VIBEY_BUS_AMQP_URL` is already set or `VIBEY_SURFACES_TRANSPORT=direct`. Elsewhere the script says what is still yours to do. Surfaces are reached through their lanes by default, so vibey needs the URL to start, and `vibey surface serve --all` kept running. |
| Ollama | macOS: `brew install ollama` and `brew services start ollama`. Linux: Ollama's own installer, downloaded first and then run | `VIBEY_FULL_OLLAMA=0` | Skipped when `ollama` is already on your `PATH`. On a Mac without Homebrew it stops and points you at https://ollama.com/download. |
| Model | `vibey install --model` | `VIBEY_FULL_MODEL=0` | Pulls the tag `vibey models --default-tag` prints: the heretic v2 build of GPT-OSS 20B, `hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE`, 12.1 GB ([ADR-0099](../architecture/decisions/0099-heretic-v2-of-gpt-oss-20b-is-the-sovereign-default-model.md)). It pulls nothing when the model is there. |
| Clients | `vibey connect --yes` | `VIBEY_FULL_CONNECT=0` | Writes vibey into every chat and editor client it knows. `VIBEY_FULL_CONNECT_CLIENTS="claude_code zed"` limits it to those. Claude Code and VS Code entries go into the folder you ran the installer from. |

When the step needs `sudo` and there is no terminal to ask on, it stops and tells you what to run
instead.

### Every option and switch the installer reads

| Option or variable | Default | What it does |
|---|---|---|
| `--full` | off | Runs the setup steps above after installing. |
| `--from-source DIR` | none | Clones the whole repository into `DIR` (or updates it with `git pull --ff-only`), builds it with `uv sync --extra dev`, and installs the commands from that copy. |
| `--help` | | Prints the usage, also when piped through `curl` (`... \| sh -s -- --help`). |
| `VIBEY_ENGINE_EXTRAS` | `hub` | The engine's extras. `hub` carries what `vibey serve`, `vibey hub` and the hub `vibey mcp` starts need. Set it empty for the bare engine. |
| `VIBEY_ENGINE_PACKAGE` | `vibey-engine` | The package to install. `VIBEY_ENGINE_PACKAGE='vibey-engine==1.0.1'` pins a version. |
| `VIBEY_REPOSITORY` | `https://github.com/the-vibey-project/vibey.git` | What `--from-source` clones. |
| `VIBEY_UV_INSTALLER` | `https://astral.sh/uv/install.sh` | Where `uv` comes from when it is missing. |
| `VIBEY_OLLAMA_INSTALLER` | `https://ollama.com/install.sh` | Ollama's installer on Linux. |
| `VIBEY_FULL_POSTGRES`, `_DATABASE`, `_MIGRATE`, `_RABBITMQ`, `_OLLAMA`, `_MODEL`, `_CONNECT` | `1` each | `0` skips that step. |
| `VIBEY_FULL_CONNECT_CLIENTS` | every client | Client ids for `vibey connect --client`, separated by spaces or commas. |
| `VIBEY_TTY` | `/dev/tty` | Where a password prompt is read from, since a piped script's input is the script itself. |

The script needs no Python of its own: `uv` downloads Python 3.12 when none is on your `PATH`.
It installs into `uv`'s tool folder (usually `~/.local/bin`). Every run is a reinstall
(`uv tool install --reinstall`), so it replaces all of vibey's dependencies each time: slower
than an upgrade, and exactly what repairs a broken install
([ADR-0082](../architecture/decisions/0082-install-copy-reinstall-and-a-core-that-stays.md)).

The engine package installs these commands: `vibey`, `claudeloop`, `codexloop`, `gptossloop`,
`qwenloop`, `vibey-gh`, `vibey-skills`, `vibe-skills`, `vibey-bootstrap` and `azbootstrap`. That
is four `*loop` runners; `claudeloop-local` is a profile of `claudeloop`, not a command, and
`cursorloop` and `agyloop` were retired by
[ADR-0078](../architecture/decisions/0078-retire-cursorloop-and-agyloop.md).

### Without `--full`: the manual path { #without-full-the-manual-path }

The same command without `--full` installs only vibey. Then do the rest yourself, in this order.

1. **Install vibey.**

   ```bash
   curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh
   ```

2. **PostgreSQL 14 or newer.** Use your own, or let vibey install it:

   ```bash
   vibey install --postgres
   ```

   `vibey doctor --install-postgres` does the same when PostgreSQL is missing or stopped.

3. **The database, its two roles and the migrations.**

   ```bash
   vibey install --database
   ```

   It prints the `export VIBEY_PG_URL=...` line to keep and the one-command form of
   `vibey migrate` for later upgrades. Options: `--db-name` (default `vibey`), `--owner-role`
   (`vibey`), `--app-role` (`vibey_app`), `--admin-user` (you with Homebrew, `postgres` through
   `sudo` with `pacman`, `apt-get` or `dnf`).

4. **Bring it up.** vibey reaches its surfaces through lanes, which need RabbitMQ:
   `vibey install --rabbitmq` on Arch Linux and macOS, then export
   `VIBEY_BUS_AMQP_URL=amqp://guest:guest@localhost:5672/` and keep `vibey surface serve --all`
   running; or export `VIBEY_SURFACES_TRANSPORT=direct` to reach surfaces in-process. Once the
   database is migrated and `VIBEY_PG_URL` is set,
   [`vibey up`](../reference/cli.md#vibey-up) checks the database and starts the hub and one
   worker for every project, skipping whatever already runs; `vibey doctor` then checks the whole
   install.

   ```bash
   vibey up
   ```

5. **Keep `VIBEY_PG_URL`** in your shell profile, and require `scram-sha-256` in `pg_hba.conf`
   ([SECURITY.md, section 7](https://github.com/the-vibey-project/vibey/blob/develop/SECURITY.md)).

6. **Ollama.** On macOS, install the app from https://ollama.com/download and open it once, or
   run `brew install ollama` and `brew services start ollama`. On Linux, run Ollama's installer:

   ```bash
   curl -fsSL https://ollama.com/install.sh | sh
   ```

7. **The model.**

   ```bash
   vibey install --model
   ```

   The stock `gpt-oss:20b` is the opt-in alternative (`VIBEY_SOVEREIGN_MODEL=stock`); see
   [Local models on Ollama](local-models-ollama.md).

8. **Connect your chat and editor clients** (optional), from the folder you will work in:

   ```bash
   vibey connect --yes
   ```

   [Use vibey from another tool](drive-from-an-llm.md) explains what this writes and where.

9. **Optional extras.** `vibey searxng install` runs a local search engine so the local model's
   research can search the web ([ADR-0102](../architecture/decisions/0102-local-first-search-and-a-provisioned-searxng.md)).
   `vibey supervisor install` writes service files that keep the worker running across reboots
   and prints the command that loads them; it never loads them itself. Paid engines are
   optional: `claudeloop` needs you signed in to Claude, and `codexloop` needs the `codex`
   program installed and signed in.

### Install with `uv` directly

```bash
uv tool install 'vibey-engine[hub]'
```

`pip` and `pipx` can install the same package but are not tested
([system requirements](../reference/system-requirements.md)); those need Python 3.12 or newer.

### From a TypeScript, Rust, C or C++ project

vibey has a client for each of these languages. The client runs the vibey you already have, or shows the
`uv tool install` command for its own version and asks first. With no terminal to ask on, it installs only
when `VIBEY_ENGINE_INSTALL=yes`, and otherwise exits 78. `VIBEY_ENGINE_BIN` names an engine to use instead.

It installs vibey itself and nothing else: PostgreSQL, the database and the message broker are still set up
as on this page. None of the clients is published yet, so each guide starts from a clone:
[TypeScript or JavaScript](use-from-typescript.md), [Rust](use-from-rust.md), [C or C++](use-from-c-and-cpp.md).

### Read what `vibey doctor` says { #read-what-vibey-doctor-says }

`vibey doctor` checks this machine and prints one line per check, marked `PASS`, `WARN`, `FAIL`
or `UNKNOWN`. It exits 1 only when a local check fails (for example the database's
authentication, or a hub listening where `vibey.toml` does not allow), or with `--conformance`
when an engine fails it. A paid engine that is not signed in shows `FAIL` and does not change the
exit code. `vibey doctor --json` prints the same as one JSON document.

| What you see | What it means | What to do |
|---|---|---|
| `gptossloop ... auth FAIL ... model ... is not served ...; pull it first` | `gptossloop` is switched on and Ollama answers, but the default model is not in it. | `vibey install --model`, or the `ollama pull` line it names. |
| `postgresql NOT INSTALLED` | No PostgreSQL client tools on your `PATH`. | `vibey install --postgres`. |
| `UNKNOWN ledger-guard`, `db-passwordless`, `gate-notices` with `VIBEY_PG_URL is not set` | The database checks cannot run. | Export the `VIBEY_PG_URL` line, open a new terminal, run it again. |
| `FAIL local-auth` | PostgreSQL still accepts connections without `scram-sha-256`. | Add the `pg_hba.conf` lines from SECURITY.md section 7 and restart PostgreSQL. |
| `claudeloop ... auth FAIL ... no credentials found` | Claude's command line is bundled but not signed in. | Only if you want the paid engine: sign in to Claude. |
| `codexloop ... codex-cli: codex not found` | The Codex program is not installed. | Only if you want the paid engine: install `codex` and run `codex login`. |
| `WARN supervisor-worker` | No service keeps a worker running across reboots. | Optional: `vibey supervisor install`. |
| `WARN claude_code:mcp-server missing ...` (the `llm-tooling` section) | That client has no vibey entry in this folder. | Run the `vibey connect --client ...` command it names. |
| A Sabbath line | From sundown Friday to sundown Saturday, where your machine is, vibey starts no new work by default. | See [The Sabbath](sabbath.md). |

### The krypton apps are retired { #the-krypton-apps-platform-by-platform }

vibey is driven from the editor or chat assistant you already use, over ACP and MCP
(ADR-0108); the krypton desktop
app, the phone and web app and the `krypton` browser launcher no longer have sources in this
repository and are not built or released any more. Versions already published stay where they
are (PyPI keeps `krypton-app`, GitHub Releases keeps the files attached to earlier releases),
but nothing new is built for them.

- **To connect vibey to an assistant or editor:** run `vibey connect` (add `--dry-run` to see
  what it would write). The [ACP guide](acp.md) covers Zed and the other ACP editors, and
  [Use vibey from another tool](drive-from-an-llm.md) covers MCP hosts.
- **To keep the hub running** without a launcher: `vibey hub start` starts it in the
  background, does nothing if one already runs, and `vibey hub stop` stops it. `vibey acp`
  installs user-level services that keep the hub and a worker running.
- **To remove an earlier krypton install,** see [Remove the krypton interfaces](#remove-the-krypton-interfaces).
- **The VS Code extension** is retired (ADR-0108); VS Code is a host for vibey over MCP, set
  up with `vibey connect --client vscode`.

`vibey hub pair`, `vibey hub devices` and `vibey hub revoke` still exist, with the hub's pairing
routes ([ADR-0071](../architecture/decisions/0071-hub-pairing-and-trust.md)); no client in this
repository uses them now.

### Copy the whole codebase

```bash
curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh -s -- --from-source ~/vibey
```

That clones every commit into `~/vibey`, builds it with `uv sync --extra dev`, and installs the
commands from that copy, so what you run is what you can read and change. Run it again and it
updates the same copy instead of making a second one. If the repository's home is ever gone, the
[Rebuild](../continuation/rebuild.md) prompt starts from any surviving copy.

### Reinstall or upgrade

Run the same install command again. It reinstalls the newest published vibey in place. With
`--full`, every setup step is repeated, and each one leaves finished work as it is.

A breaking change takes a minor version, never an automatic 2.0.0 (`[version] max_major = 1` in
`.vibey-gh.toml`), so read the changelog even for a minor upgrade. Before an upgrade:

1. **The numbers restarted.** On 2026-11-13 the version was reset from the old 4.x line (4.6.0
   was the last) to 0.3.0; 0.4.0 and 1.0.1 followed. They are all newer than 4.6.0, so a tool
   that compares version numbers may not offer them as an upgrade. Run the install command
   again instead: it reinstalls from the newest release.
2. **`vibey -v` changed meaning.** It now prints the version (`vibey-engine <version>`). Verbose output moved to `-d`
   (`-dd`, `-ddd`) or `--verbose`, so anything that ran `vibey -v`, `-vv` or `-vvv` for logging
   must change.
3. **Migrate the database.** A two-role install does not migrate itself: run
   `VIBEY_PG_MIGRATE_URL=<owner DSN> vibey migrate` after upgrading (`vibey install --database`
   does the same on a local PostgreSQL). Only a single-DSN install migrates when it starts, and
   that install fails `vibey doctor`'s `ledger-guard` check.
4. **Re-run `vibey doctor --conformance --record`** afterwards: engine contracts and
   conformance checks can gain new checks between releases.
5. **Read the changes.** [CHANGELOG.md](https://github.com/the-vibey-project/vibey/blob/develop/CHANGELOG.md)
   and the `changelog.d/` notes not yet folded into it, for the versions between yours and the
   target.

Where releases come from: every push to `develop` publishes a uniquely versioned dev build
(`X.Y.Z.devN`) to TestPyPI, and every push to `main` publishes to PyPI. One package publishes,
`vibey-engine`, the engine family (`vibey-engine.yml`;
[ADR-0069](../architecture/decisions/0069-two-packages-vibey-engine-and-krypton-app.md), and the
apps it once published beside were retired by ADR-0108). After a successful `main` release, `github-release.yml`
tags that exact commit (`vibey-v<version>`) and creates the matching GitHub Release. The in-tree
`vibey-gh` owns versioning and release
([ADR-0028](../architecture/decisions/0028-vibey-gh-owns-release-and-provenance.md)).

### Remove the krypton interfaces

For machines that installed the retired apps.

```bash
curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/uninstall-krypton.sh | sh
```

On its own it changes nothing: it lists what it found. Add `--yes` to remove it:

```bash
curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/uninstall-krypton.sh | sh -s -- --yes
```

It removes the `krypton` command (whether uv, pipx or pip installed it), the editor extension from
every VS Code-family editor that has it (`code`, `code-insiders`, `codium`, `cursor`,
`windsurf`), and krypton desktop: the Flatpak, the four files the Ubuntu tarball put under
`/usr`, and the macOS app, after checking the app really is krypton's. Settings and the desktop's
pairing with a hub are kept unless you add `--purge`; before you do, it prints the
`vibey hub revoke` command that makes the hub forget the device too. It never asks for
administrator rights: a file only root may remove is printed as a `sudo` command for you to run.
The phone app is removed on the phone. To remove only the launcher: `uv tool uninstall krypton-app`.

### What is never uninstalled

vibey-engine's core (the engine, its runners, the `vibey` command and its TUI, its data, its
database, and the models it runs on) has no uninstall script and never will (sub-doctrine 10.m,
[ADR-0082](../architecture/decisions/0082-install-copy-reinstall-and-a-core-that-stays.md)).
It is your machine: you can still remove anything with your own tools, such as
`uv tool uninstall vibey-engine`. The project simply never offers to destroy its core.

## When it goes wrong

| What you see | What it means | What to do |
|---|---|---|
| `install: unknown option --full (try --help)` | You are running an old saved copy of the script. | Run the one command above, which fetches the current script. |
| `vibey: command not found` after the installer | `uv`'s tool folder is not on your `PATH` (common when `uv` was already installed elsewhere, or the terminal predates it). | `uv tool update-shell`, then open a new terminal. Or add `export PATH="$(uv tool dir --bin):$PATH"` to your profile. |
| `vibey doctor` reports an engine `NOT INSTALLED` | The `*loop` commands ship in `vibey-engine`, so this is a `PATH` problem, not a missing package: `vibey` runs from one environment while `PATH` points at another (a venv whose `bin/` is not exported, a shadowing `uv tool` shim, a system `python` install). | In the environment that runs `vibey`, `python -c 'import shutil; print(shutil.which("claudeloop"))'`. If it prints nothing, put that environment's `bin/` on `PATH`, or `uv tool install --reinstall 'vibey-engine[hub]'`, then run `vibey doctor` again. |
| `vibey doctor` fails `ledger-guard` | One connection string for everything: the application role could rewrite the ledger. | Split the roles ([database roles](../reference/configuration.md#database-roles)). |
| `install: the postgres step failed ...` (or any step) | That step's command failed; the message above it says why. | Fix that, then run the command it names, or the whole installer again. |
| `install: the ... step needs sudo ..., and there is no terminal to ask on` | The script was run where it cannot ask for your password. | Run it from a terminal, or skip that step with its `VIBEY_FULL_*=0` switch and do it by hand. |
| `install: the ollama step uses Homebrew on macOS, and brew is not here` | No Homebrew on this Mac. | Install the Ollama app from https://ollama.com/download, open it once, and run the installer again. |
| `No module named 'fastapi'` from `vibey serve` or `vibey hub start` | The engine was installed without its `hub` extra (`uv tool install vibey-engine`, or `VIBEY_ENGINE_EXTRAS=""`). | `uv tool install --reinstall 'vibey-engine[hub]'` |
| `DatabaseNotConfigured` | `VIBEY_PG_URL` is not set in this terminal. | Export the line from your profile, or open a new terminal. |
| `SurfaceTransportNotConfigured` | Surfaces are reached through their lanes by default, and no AMQP URL is set. | `vibey install --rabbitmq`, then export `VIBEY_BUS_AMQP_URL`; or export `VIBEY_SURFACES_TRANSPORT=direct` to keep surfaces in-process. |
| `vibey new` exits 75 | The Sabbath: sundown Friday to sundown Saturday, vibey starts no new work. | Wait, or add `--ignore-sabbath` to that one command ([The Sabbath](sabbath.md)). |
| macOS says krypton "cannot be opened" | Gatekeeper's quarantine flag on an app that is not notarised. | `xattr -dr com.apple.quarantine /Applications/krypton.app` |

## Where next

- [Use vibey from another tool](drive-from-an-llm.md): connect Claude Code, Codex, Cursor or Zed
  and run projects from chat.
- [Drive a project from anywhere](drive-a-project.md): start, answer, pause and unwind a project
  from a terminal, a chat assistant or Zed.
- Call vibey from your own [TypeScript](use-from-typescript.md), [Rust](use-from-rust.md) or
  [C or C++](use-from-c-and-cpp.md) program.
- [Local models on Ollama](local-models-ollama.md): the model, its settings, and how to run
  unattended.

## Say it in one line

One command, with `--full`, installs vibey and sets up PostgreSQL, the database, Ollama and the
model; you keep the `VIBEY_PG_URL` line and lock PostgreSQL with scram-sha-256.
