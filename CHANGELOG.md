# Changelog

Every release of the vibey engine, newest first. The engine publishes to PyPI as
[`vibey-engine`](https://pypi.org/project/vibey-engine/); earlier releases were published as
`vibey`. Releases are tagged `vibey-v<version>`. Headings carry the release commit's date, and
0.2.0 through 0.6.0 were reconstructed from the release commits on 2026-09-15 (ADR-0028).

**Version numbers below 1.0 have been used twice.** The entries from 0.3.0 to 0.8.0 dated August
and September 2026 belong to the first numbering. The count later reached 4.6.0 and was restarted
at 0.3.0 on 2026-11-13, so the tags that exist today, `vibey-v0.1.0` through `vibey-v0.4.0`, do not
all name the releases described under the same numbers here: `vibey-v0.3.0` and `vibey-v0.4.0`
were cut in November 2026, and no tags remain for 0.5.0 to 0.8.0.
1.0.1 is the first release of the 1.x line.

The design behind these releases is written up as a research paper —
[PDF](https://the-vibey-project.github.io/vibey/main/paper.pdf) ·
[HTML](https://the-vibey-project.github.io/vibey/main/paper/) — and the complete documentation is
published as a book — [PDF](https://the-vibey-project.github.io/vibey/main/book.pdf) ·
[EPUB](https://the-vibey-project.github.io/vibey/main/book.epub).

## [Unreleased]

## [1.3.0] (2026-12-30)

### BREAKING CHANGES

- **Claude is chosen first.** A local engine now takes work only when `--engines` or
  `[engines].enabled` names it, or a declared failover does; its feature switch alone no longer
  routes BUILD to it. To build on a local model, run `vibey worker --engines gptossloop`.
- When no engine can take a job and waiting cannot change that (not installed, not conformant,
  login failed), the job parks at a `no_usable_engine` gate with each reason, instead of being
  deferred forever.

### Bug Fixes

- A BUILD run's work is now committed on the item's branch however the run ends, so a retry
  no longer wipes what a local engine wrote.
- A run that reports completion with no change against its base, or without a file its
  verification names and the item was to write, now fails and follows the retry ladder.
- `build.verify` reviews the branch's diff against its base (it was `git diff HEAD`, which
  misses committed and new files) and names changed files the item did not declare.
- vibey's generated block in `CLAUDE.md`, `AGENTS.md` and the other router files no longer
  reaches the branch.
- A worktree with uncommitted files is kept after integration instead of being deleted; the
  job result says why.
- **Claude works from a git worktree and beside your MCP servers.** `claudeloop doctor` took a linked worktree (where `.git` is a file) for no repository, and counted "you have MCP servers" as a failure; either one ruled Claude out as if its login had failed. Both are now warnings, a listing that does not answer says so, and a job that cannot be placed quotes the check that failed (migration `0029`; run `vibey migrate`).
- **Unattended sessions are no longer offered your connectors.** vibey starts every Claude session with the new `claudeloop run --strict-mcp`, which keeps out the MCP servers from your settings, plugins and claude.ai connectors (mail, chat, drive, browser). `resume` keeps it. A `claudeloop run` you start yourself is unchanged.
- The `low`, `medium` and `high` presets use `claude-sonnet-5-6`, `claude-opus-5-6` and `claude-fable-5-2`. A failed conformance run quotes the engine's own error, such as `model_not_found`.
- The preflight's repair hint gives the command that works: `vibey doctor --conformance --record --project <id>`.
- `claude-agent-sdk` 0.2.205 or newer is required. Its bundled Claude Code is what a run launches, and older ones refuse `claude-fable-5-2`.
- Design and decompose now run the same `claudeloop` that `vibey doctor` checks and build runs use.
  Before, an older install elsewhere on `PATH` could run instead and reject `--strict-mcp`.
- `vibey mcp` no longer exits when the hub is slow to start: the call fails, and says why the
  hub stopped (for example pending migrations).
- `vibey hub start` notices at once when the hub it launched has exited.
- Plain `vibey doctor` reports pending migrations.
- `vibey queue list` names the project it picked and says how much ready work other projects hold.
- `vibey cost` says that DESIGN and DECOMPOSE spend is not recorded.
- Commands that only read the database, such as `vibey projects`, no longer need an AMQP URL.
- `vibey serve` prints an error with its code instead of a traceback, so `vibey mcp` can say why the
  hub stopped, such as pending migrations (E0060).
- A stopped worker releases its job at once instead of leaving it leased for two hours, and
  build leases are 30 minutes (renewed while the job runs).
- `vibey worker` without `--project` serves the newest project that is not finished or
  abandoned, and names it before doing anything.
- `vibey doctor` logs warnings only; `-d` restores the rest.

## [1.2.0] (2026-12-29)

### Features

- A C and C++ client in `clients/c/`: the Rust client behind a C99 header and a C++17 one, with CMake, pkg-config, vcpkg and Conan support, so its users need no Rust. It is attached to each GitHub release (ADR-0142).
- The npm, crates.io, and C and C++ clients carry the engine's version, set by the same release. npm and crates.io publishing is declared and switched off in `packaging/channels.toml` until the first versions are up; the C and C++ archives and their vcpkg and Conan recipes are attached to each GitHub release (ADR-0142).
* **hub:** `vibey hub status --json` tells a program how to reach the hub (a loopback URL, the
  certificate and the agent token's file, never the token), and every operation and success body
  in `docs/reference/hub-api.json` now has a stable name, so a client in any language can be
  generated from it.
- A Rust crate, `vibey-engine`, in `clients/rust/`: the `vibey` command and a typed async client of the hub, with no engine logic of its own. It is not published yet (ADR-0142).
- An npm package, `vibey-engine`, in `clients/typescript/`: the `vibey` command and a typed client of the hub for Node, with no engine logic of its own. It is not published yet (ADR-0142).

### Bug Fixes

- The TypeScript client refuses a path value of `.` or `..`, which would have reached another hub route.
- The managed `conventional-commits.yml` names the ref each pinned action follows, so `vibey-gh pin-actions` can check it for staleness.
- CI on `develop` and `main` is re-run by itself when it is red only because GitHub never assigned a runner. A run with a real failure is left alone.
- The Rust client's type generator compiles again. It now uses the `schemars` types its own dependency `typify` brings, so the two versions cannot drift apart.

### Documentation

- Guides for calling vibey from TypeScript, Rust, C and C++. The client READMEs now show the answer a design interview reads.

## [1.1.0] (2026-12-28)

### Features

- `vibey ledger tiers`, `archive`, `verify` and `restore`: tier status, a content-addressed archive of the sealed segments on the blob surface, hash-walk and deep verification, and a verified bit-for-bit rebuild into a file. `[ledger] archive_bucket` names the bucket. No ledger row is removed (#114).
- `vibey-gh estimate` can take a pin from the lockfile (`[estimate] locked_pins`, `pin_lock`), and
  this repository now declares its pins and per-stage network endpoints, so software stability and
  the three network coordinates are measured (#134). Endpoints are contacted only with `--online`.

### Bug Fixes

- Choosing `VIBEY_SURFACES_TRANSPORT=direct` is honoured when no configuration resolves, instead of the process refusing to start under the `queue` default (#1022).
- **gh:** the merge train passes the default branch to its promotion step as an environment variable, so a branch name is never pasted into a shell script. The workflow audit's baseline drops from 63 to 62. That audit had stopped CI before its tests ran, which hid 13 tests still expecting surfaces to be reached in-process; they now match the `queue` default.
- `develop` is green again on two ratchets: the corpus index reads its `meta` row through one statement, and the service-mode BUILD test moves the queue's clock past a deferral instead of sleeping (#226, #1029).
- **`vibey --help` lists `corpus` in a panel** (`src/vibey/cli/engine/services/help_layout.py`), under "Watch and steer", instead of leaving it under an unnamed heading.
- The local review of a pull request reads the changed files on a runner without `cmp`, such as a bare Arch Linux image. Before, it treated every file there as binary and reviewed the diff alone.
- **docs:** the documentation site can be published again. Four topic papers under `docs/` were each named `paper.pdf`, the name kept for vibey's own paper, so the release check refused the 1.0.1 site. Each now carries its own name, for example `docs/social-philosophy/paper/social-philosophy-paper.pdf`, and a test keeps the reserved names free.

### Documentation

- The architecture diagram, ADR-0094, ADR-0133 and the queued send adapters no longer describe the surface lanes, `vibey surface dead-letters` or `requeue` as unbuilt or unwired, or the `queue` default as unmerged (#1037).
- Every plugin README follows one shorter pattern: what the plugin helps with, when to use it, how to install it, and what each skill covers. Skill names are unchanged.

## [1.0.1] (2026-12-27)

- **gh:** `[conversation] trigger = "@vibey-gh"` loads again instead of being refused as a repeat of the default legacy handle, and `vibey-gh check` advises naming `@vibey` (#145).
- **engine:** every ledger reader (range and whole-ledger reads, reads by kind, search, the state export, and the gate, failure, dispatch, rotation and queue-reap stores) now answers from sealed segments as well as raw rows. Nothing removes a row yet (ADR-0138 condition 2.4, #114).
- **engine:** with `[engines] invocation = "service"`, BUILD selection now honours engine failover and hybrid dispatch, rechecks ageing paid logins (a worker up for a day stopped selecting paid engines), and ledgers `EngineSelected`, as in-process selection does. Service mode is still not the default (#381).
- **engine:** a redelivered job no longer writes its artifacts, findings, decisions, assumptions or questions to the ledger twice (#1887).
- **engine:** residency bounds follow measured model load and run times, and each change is ledgered (ADR-0046, #705).
- **engine:** the resident seat scheduler keeps one model loaded and switches only between runs (ADR-0046, #579).
- **engine:** a model runtime seam over Ollama that lists loaded models and unloads one (ADR-0046, #578).
- **engine:** a seat host publishes a run's progress, takes control commands, stops superseded attempts and drains on shutdown (ADR-0046, #576).
- **engine:** the seat host fences each worktree, abandons a run its predecessor left unfinished, and rebinds a redelivered request to the run already going (ADR-0046, #575).
- **engine:** a worktree fence, so one run at a time owns a worktree and a newer attempt stops the older one (ADR-0046, #574).
- **engine:** the seat host, one model's consumer of its seat queue, refusing a second instance of a model (ADR-0046, #573).
- **engine:** a local run executor for the loop services, running one request against one local engine binary (ADR-0046, #560).
- **engine:** a route store and a loop cursor store, so a route is decided once (ADR-0046, #558).
- **engine:** a run result store and a loop measurement log for the loop services (ADR-0046, #555).
- **rotation:** the loop routing and routed-adapter-binder ports, with in-memory implementations (ADR-0046, #554).

### BREAKING CHANGES

**`queue` is now the default surface transport (sub-doctrine 8.f, #1022, #1023).** Surfaces
default to their lanes; a process with surfaces configured and no lanes running fails its first
surface call with `SurfaceLaneUnavailable`, naming `vibey surface serve <name>`;
`VIBEY_SURFACES_TRANSPORT=direct` restores in-process surfaces with a warning that 8.f is not held.

Before upgrading an existing install:

- Name a broker: `VIBEY_BUS_AMQP_URL` or `[bus] amqp_url`. Without one, every command that opens
  the application fails at start. `vibey install --rabbitmq` installs one on Arch Linux and macOS.
- Run the lanes: `vibey surface serve --all` (the chart renders them itself).
- Supervised services: add `VIBEY_BUS_AMQP_URL` to their environment file; `vibey acp` waits to
  load the worker until it is there.
- Helm: the release needs `surfaces.rabbitmq.enabled` or `broker.existingSecret`, or
  `surfaceLanes.transport=direct`.
- No new cache is required: Valkey is used only where `[cache]` is configured.
**gh:** the sovereign review and triage go through sovereignloop when `VIBEY_BUS_AMQP_URL` is set and a router and seat are consuming; otherwise they call Ollama directly, and the verdict's summary names the route (#612). `[pr_automation.fallback]` gains `route` (`auto`, `loop`, `direct`) and `loop_command`. **Breaking:** review and triage summaries now carry the route label.
- `vibey loop ask` asks a sovereignloop seat one schema-constrained question; `--check` says whether one can answer. `gptossloop ask` is the seat's side of it (#612).
BREAKING: bare `vibey install` now installs the default local stack of Arch Linux, Fedora or macOS
instead of exiting 2 (#685). `--only`, `--with`, `--ollama`, `--rabbitmq`, `--yes`, `--no-model`,
`--model-name` and `--check` narrow or extend it, and an invalid `VIBEY_OLLAMA_VARIANT` exits 2
(#617). `--postgres`, `--database` and `--model` work as before.
- `vibey worker --cloud {memory,cli}` replaces `--azure`: `cli` runs the CLI of each project's declared `[deploy].target`. `--azure` stays as a hidden alias, and `--azure az` now refuses a project whose target is not `azure`. A project that stored no `[deploy]` takes its repository's `vibey.toml`, and an invalid declaration there is now refused.
- `[surfaces]` and `[surfaces.cache]` declare the queued surface lanes' settings. `adapter_timeout_seconds` may no longer exceed `operation_timeout_seconds` (default 60): a config setting it from 61 to 600 must raise `operation_timeout_seconds` too.
**BREAKING: `vibey -v` is now the version flag, and verbose moves to `--verbose` or `-d`** (`vibey` CLI). `vibey --version` and `vibey -v` print two lines, `vibey-engine <version>` then `krypton-app <version>` (`krypton-app not installed` when the app is absent), and exit 0 before any subcommand is parsed, so `vibey -v status` prints the versions and does not run `status`. The counted verbose flag keeps `--verbose` and gains the short form `-d`: `-d` debug, `-dd` also third-party libraries, `-ddd` full payloads and the LLM wire log. Anything that ran `vibey -v`, `-vv` or `-vvv` to get logging must now run `vibey -d`, `-dd` or `-ddd`. The `claudeloop` and `codexloop` commands keep their own `-v`.
**BREAKING: one package, `src/vibey/<layer>/<context>/`, one class per file, every behaving class behind its interface** (the whole engine family). The importable names `claudeloop`, `codexloop`, `qwenloop`, `vibey_runners`, `vibey_gh`, `vibey_bootstrap` and `vibey_skills` are gone: everything lives under `vibey` as nine layers (`domain`, `application`, `infrastructure`, `cli`, `tui`, `capabilities`, `jsonrpc`, `mcp`, `bootstrap`) and eight contexts (`engine`, `claudeloop`, `codexloop`, `qwenloop`, `runners`, `gh`, `bootstrap`, `skills`), built from one `pyproject.toml` with no uv workspace. A class lives in a file of its own name, a shell (model or contract) sits in `models/` or `contracts/`, every other class subclasses the Protocol in `interfaces/` beside it, there is no module-level function and every `__init__.py` holds only the provenance header. The ten console scripts keep their names, and `vibey-approval-check` is new. Anything that ran `python -m vibey_gh...`, `python -m claudeloop...` or imported a former package name must call the console script (`vibey-gh ...`, `claudeloop ...`) or import the new path; re-render adopter hooks and workflows with `vibey-gh install`. The new law is ADR-0115 to ADR-0119 and sub-doctrines 9.j to 9.l, ratified by merging.
Removed the krypton mobile and web app (`clients/app`) and the `krypton-app` launcher package (`clients/krypton-app`), with their CI jobs (`krypton-app`, `app`), the `krypton-app.yml` publishing workflow, the web, Android and iOS release builds, the `--with-krypton` option of `scripts/install.sh` (it now exits 2 and points at `vibey connect`) and the self-healer's npm lane for the app. `vibey --version` and `vibey -v` print one line, `vibey-engine <version>`, where they used to print a second line for `krypton-app`. The requirements tooling no longer measures the app. ACP is the primary interface (ADR-0108). Nothing already published is unpublished: PyPI keeps `krypton-app` and earlier GitHub Releases keep their files. `@vibey/core` stays for the VS Code extension until it is retired.
**BREAKING: the krypton desktop app is removed** (`clients/desktop`). It was C on GTK 4. Removed with its CI job, its Flatpak, tarball and macOS release jobs, the macOS bundler and the desktop floors in the requirements tables (ADR-0108). The Linux distributions the requirements tables declare no longer name a CI job that proves them: each says `pending`. `scripts/uninstall-krypton.sh` stays, so a person who installed the desktop app can still remove it. Already released desktop binaries are not touched.
The third-party `pr-af` reviewer is removed, with its `[pr_automation.pr_af]` table and its OpenRouter key; a configuration that still enables it is refused (ADR-0121).
Removed the krypton VS Code extension (`clients/vscode`) and the shared `@vibey/core` package (`packages/vibey-core`), with their CI jobs (`vibey-core` and the two `VS Code extension` jobs), the `openvsx.yml` publishing workflow, the `.vsix` release build and target, the extension's design-token and icon outputs, its guide and screenshots. VS Code, Cursor, Zed and other editors reach vibey through `vibey connect` over MCP and ACP, which is the primary interface (ADR-0108). The root `package.json` now holds only the TypeScript compiler the checked-in artifacts are built with, and the npm advisory gate (`vibey-gh advisory-check`) runs in the lint job. `scripts/uninstall-krypton.sh` still removes the extension from machines that have it. Nothing already published is unpublished: Open VSX keeps `the-vibey-project.krypton` and earlier GitHub Releases keep their files. The two `VS Code extension` checks are still declared as required in `.vibey-gh.toml` until the operator changes the ruleset.

### Features

The email, SMS, messaging and SIEM ports have queue-backed adapters that return once the broker holds the send. The composition root does not choose them yet.
The choice between each surface's sovereign adapter and its in-memory twin now lives in one class, `DirectSurfaceFactory`. Behaviour is unchanged.
`SurfaceTransportSelector` chooses queued or direct surfaces from `[surfaces] transport`, and refuses `queue` without an AMQP URL instead of falling back. Nothing uses it yet.
AppResources carries the surface-operation and dead-letter stores (`surface_operations`, `surface_dead_letters`), PostgreSQL in production and in memory in the test app (#1007).
`[surfaces] transport = "queue"` now takes effect: the application reaches each sovereign surface through its lane over one broker connection, and a `queue` transport with no AMQP URL fails the start. `direct` stays the default and changes nothing.
`SurfaceRequeuer` grants a parked surface operation once: it republishes the retained request, marks the dead letter answered and ledgers the grant. No command calls it yet.
`vibey surface serve <name>|--all` runs surface lanes, and `vibey surface ping <name>|--all` asks each lane who it is.
`vibey surface requeue <id>` grants one parked surface operation, publishing its request to the lane again.
`vibey surface dead-letters` lists the operations a surface lane parked, from PostgreSQL, as lines or `--json` (#1011).
The chart's cache runs Valkey (`valkey/valkey:9.1-alpine`, pinned by digest), the BSD-licensed server of the Redis protocol. Keys, resource names and URLs are unchanged.
The chart can run one lane Deployment per sovereign surface: set `surfaceLanes.transport: queue`.
Each lane holds only its own surface's credentials and the worker holds none of them. The
default stays `direct`.
- In queue mode each laned surface lists its lane as a component, so `Ready` means the surface is usable through vibey (#1018).
`scripts/bench_surface_lanes.py` measures what a cache read costs: directly, pipelined, and through the cache lane with and without its memo (#1020). No measurement is published with it yet.
**Service mode on an ordinary install.** With `[engines] invocation = "service"`, `vibey up`
starts the loop services the install needs (`--no-loops` skips it), and `vibey supervisor
install` and `vibey acp` keep them running. The Helm chart's `loopServices.sovereignloop.enabled`
is `auto`: on when engines are invoked as a service and the release runs Ollama. A
`VibeyProject` takes `spec.loopProfile`, so a project on the operator can name a loop service
profile. A BUILD is now tested end to end in service mode. The default stays `subprocess`
([#1029](https://github.com/the-vibey-project/vibey/issues/1029)).
On Linux, `SystemdParallelism` now sets `OLLAMA_NUM_PARALLEL` through an `ollama.service` drop-in instead of refusing. It has not been exercised on a real Ubuntu host.
CI now runs the suite on a pinned Ubuntu 26.04 runner, and the sovereign runner image is based on `ubuntu:26.04`.
- A project that declares `[ledger] standard_n` has its old ledger windows copied into verified, compressed segments by a `ledger.rotate` job, with a `LedgerSegmentSealed` record of bytes, ratio and time. No row is removed (#114, ADR-0123 stage one).
* **gh:** `vibey-gh forge-replay` now also restores milestones, tags, releases, change requests and reviews into Forgejo, and names every object and class it cannot write (#136).
- The review chain, the branch sync, the commit-subject check and the release-surfaces
  channel restore ask the forge through `vibey-gh forge`, falling back to `gh` only when the
  installed release has no such verb (#138). `vibey-gh forge change-request view --field`
  now asks GitHub for that one field rather than every fact, so a narrow lookup needs no
  more permission than it did. No workflow permission changed. The commit-subject check's
  stale-head test is its own step, after the tooling install.
- Branch sync's re-dispatch and issue automation's issue, label, comment and pull-request steps
  ask the forge through `vibey-gh forge`, with `gh` kept as the bootstrap fallback (#138). The
  local triage comment, whose `jq` filter never compiled, now posts.
- **The merge train and repository profile workflows ask the forge through `vibey-gh forge`, and `changelog.yml` renders for Forgejo** (#138). Each step falls back to `gh` when the installed release predates the verbs. A Forgejo repository gets `changelog.yml` once `[platform] token_env` names its token variable; no Forgejo rendering has been run on a live runner.
- One interaction contract (loop guard, trust, stranger opt-in, budget, text-is-data) is now shared: `vibey-gh conversation` asks it, and a new messaging responder asks the same one before it sends anything (#1510, part of #85).
- A Jira relay adapter for the issue-tracker port, held to the same contract tests as Plane and the in-memory tracker. It is declared-only: no configuration selects it yet, and Plane stays the default (#1511, part of #85).
The ledger segment benchmark of ADR-0122 is built: `scripts/ledger_codec_benchmark.py` appends measured runs to `docs/measurements/ledger-codec.jsonl`, generates the table on the new ledger benchmarks page, and `render --check` fails when the two disagree (#1521).
the agency probe reads push rights from the forge and whether the checkout is writable, so `vibey-gh estimate` measures agency availability on any path without a deployment stage (#1558).
`vibey-gh estimate --cycle N` scopes the measured cost of both lanes to one project cycle, so the
paid dollars are the cycle spend `vibey cost` reports. Each unmeasured lane is `null` in JSON with
its reason.
- **Estimate:** the duration dilation φ is fitted from graded runs once there are `[estimate.phi] min_graded_runs` (30) of them, and only then does `vibey-gh estimate` or `forecast` rank what to repair; below that both say "no gradient yet" with the count (#1561).
`vibey-gh run-stage --run RUN --stage STAGE -- COMMAND` runs one stage of a predicted run and records what it did, so a run is graded from observed exit codes instead of a typed-in outcome.
`vibey-gh estimate --record-run` keeps a run's feasibility prediction, `vibey-gh grade-run` records what the run did and grades it, and `vibey-gh forecast` publishes the hits and misses.
`vibey ledger forge-capture` captures a forge's state into the ledger; a second run over an unchanged forge appends nothing (#1573).
- `vibey-gh forge-replay` restores the labels, issues, comments and issue states of a forge snapshot into an empty Forgejo repository, re-captures it and reports every difference; a dry run unless `--apply`. The Forgejo adapter now lists comments, and lists issues and change requests of every state (#1575).
- `vibey-gh forecast` and `vibey-gh forge-snapshot` reach the forge through the forge adapter.
  `forecast` follows `[platform] kind`, so a repository on GitHub must declare
  `kind = "github"`.
- `tracking-issue`, `ci-nightly`, `branch-health`, `issue-triage`, `review-outcomes`,
  `changelog ensure-label` and the release announcement reach the forge through the adapter too.
  They ran on GitHub alone before, so they stay on GitHub until `.vibey-gh.toml` declares
  another `[platform] kind`. Issue writes then work on Forgejo and GitLab; commands that read
  workflow runs refuse any forge but GitHub.
- A test fails when a module or workflow template outside the GitHub adapter starts running `gh`
  (part of #1577).
- With `[platform] kind = "forgejo"`, `vibey-gh install` and `check` use `.forgejo/workflows`: `provenance.yml` and `skip-markers.yml` are rendered there, every other template is named as not installed with its reason (#1578, vibey-gh ADR-0006). No rendering has been run on a live Forgejo runner.
The hub's OpenAPI document (`docs/reference/hub-api.json`) now declares the shape of every
success body, and a contract test calls every operation and validates its answer against it.
`@vibey` replies now post through the configured forge adapter (GitHub or Forgejo), open with a configurable machine-speech label, and report the new comment's id.
- The release-surfaces docs job now fails unless the channel site holds one non-empty paper and one non-empty book, checked by the new `vibey-gh release-surface-check`. A runner that cannot print `book.pdf` now fails the job instead of warning (#1599).
The `vibey` Arch package (`deploy/arch/PKGBUILD`) is built and installed in the clean-container proof, and its `vibey doctor` is recorded as CI evidence.
DESIGN research can read a local, offline Wikipedia corpus in shadow mode (`[design.corpus]`, `vibey corpus build` and `vibey corpus query`): a cited, licensed packet is recorded on the ledger and fed to no model. Nothing is downloaded, and Grokipedia is not supported (ADR-0141).
A corpus refresh step updates from a newer dump over an injected dump source and records `CorpusRefreshed` in the fleet ledger; re-running it does nothing.
- **engine:** a disk-fit check refuses a write that will not fit, naming the required and available space; unreadable free space refuses too. Nothing calls it yet (#1609, part of #226).
- **engine:** a quoted passage cannot be built without its source, article, revision, URL and licence, and is rendered with them. Nothing calls it yet (#1610, part of #226).
Corpus size, refresh duration and packet latency are recorded as `corpus` measurements in the fleet ledger and are publishable like every measurement.
The release-surfaces check now fails when `paper.pdf` is not a PDF or `paper.docx` is not a sound
Word package carrying the paper's title and abstract (`vibey-gh release-surface-check
--paper-source`).
`vibey corpus refresh` brings the local Wikipedia corpus to a newer dump a person has downloaded, records the change in the ledger and does nothing when run again; `build` and `refresh` refuse, before writing, an index that would not fit on disk (`[design.corpus] disk_headroom`, `disk_reserve_bytes`); refresh duration, corpus size and shadow packet latency are recorded as `corpus` measurements. Nothing is scheduled or downloaded, and Grokipedia is still not supported (ADR-0141).
The test-harness service consumes one machine's queue, one run at a time, records requests that die on the way as dead letters, and requeues a run cut short by shutdown (vibey#738).
- **ETERNITY back-offs are on the ledger (#1178).** Each time a worker backs off because the host
  is strained, it records `EternityBackedOff` with what was over its limit.
- ETERNITY pacing (#1178): `vibey worker --eternity` or `[eternity] enabled` runs one job at a time on a host, rests to an 80% duty cycle and backs off when memory, swap, load or thermals are strained or the host is on a battery; `vibey eternity` and `vibey doctor` show it.
- Enqueue and dependency release write their job dispatches to the outbox, for the RabbitMQ backend (#357).
- The RabbitMQ backend claims a job by dispatch generation and stamps what was published (#626).
- An answered gate dispatches the job it re-readies, for the RabbitMQ backend (#362).
- A publisher and relay send job dispatches from the outbox to the broker, with publisher confirms (#360).
- The RabbitMQ backend re-sends dispatches that look lost and parks a dead-lettered job at a delivery_exhausted gate (#627).
- A RabbitMQ job repository composes the dispatch records, relay, held deliveries and miss policy behind the job repository port (#363).
- [queue] backend = rabbitmq (or VIBEY_QUEUE_BACKEND) composes the RabbitMQ queue, and the worker sizes and drains its consumer (#364).
- With queue.backend=rabbitmq, KEDA scales the worker from its project's queue, and refuses an unbound worker.project (#378).
- A nack, a defer and a reaped lease on the RabbitMQ backend now write the job's next dispatch in the same transaction, so the job is re-sent without waiting for the lost-dispatch sweep (#890).
**engine:** `EngineInvocationSettings` reads how engines are invoked, environment first, and a missing loop-bus URL is refused by name (#607). Nothing composes it yet.
- **Received chat messages can reach the responder (#1513).** A Matrix `/sync` adapter and an
  inbox feed it, and every reply is labelled as machine speech. Nothing runs it yet.
`vibey loop submit` sends one pinned run through its loop and prints its progress (#610).
`@vibey` now answers a mention on a GitHub discussion as well as on an issue or pull request, with the same machine-speech label; `vibey-gh conversation` takes `--discussion` (#1593).
Engine selection now multiplies each candidate's weight by the evidence factor derived from its
measured runs (8.g). A sovereign engine still wins its tier, and with no measured runs selection is
unchanged (#709).
**loop service:** `ServiceEngineAdapter` submits a run to a loop and follows it on the shared worktrees volume (#587). Nothing composes it yet.
**loop service:** `ServiceEngineAdapter` sends prompts and stop to its loop, preflights over the bus, and `RoutedAdapterBinder` builds one adapter per routed job (#588). Nothing composes it yet.
**loop service:** `ServiceAdapterFactory` builds one service-mode adapter per pool engine over one shared `LoopClient` (#589). Nothing composes it yet.
**chart:** `loopServices` renders one router and one seat host per model for each loop (#377). Both are off until `vibey loop-service` exists.
- `vibey-gh forge` gains the remaining verbs the workflow templates need: workflow dispatch, check runs, commit-to-change-request, refs, compare and diff, file contents, runs and artifacts, releases, repository settings, permissions, git auth, draft change requests, and the `baseRefOid` and `headRepository` fields (#2641). No template uses them yet.
`vibey-gh forge` runs the change-request, issue and label operations a workflow step needs, through the configured forge's adapter (#2641).
**engines:** `[engines] invocation = "service"` now composes the worker over the two loops (#607). It refuses projects that declare container isolation or `engine_environment`.
**gh:** a review transport that asks the sovereignloop through `vibey loop ask` (#611).
- Branch intake now reaches the forge through `vibey-gh forge` (#2710), falling back to `gh` only when the installed tooling predates those verbs. It checks out the default branch and installs the tooling first. A test counts the `gh` calls left in each workflow template, so a new one fails.
**Breaking:** VISUAL_DESIGN follows `--provider`. With no flag, or any provider but `scripted`, `vibey work` and `vibey worker` now derive the screen inventory on the local model, where they used the scripted fake. Use `--provider scripted` for the old behaviour.
The chart runs the kopf operator by default, watching the release namespace through a namespaced Role. **Breaking:** `operator.enabled` now defaults to `true`, and an empty `operator.watchNamespace` means the release namespace unless `operator.clusterWide=true`.
**BREAKING (chart):** the forge surface runs Forgejo (sub-doctrine 8.b). `surfaces.gitea` is renamed `surfaces.forgejo`, and rendering fails if the old key is set. The forge volume is now `<release>-vibey-forgejo-data`; an upgrade from a Gitea release refuses to run until a person has annotated the old `<release>-vibey-gitea-data` volume `helm.sh/resource-policy=keep` or removed it. The forge ssh Service now reaches the image's sshd on port 22.
The forge adapter reads and writes branch rules (`branch_rules`, `create_branch_rules`, `update_branch_rules`): GitHub rulesets, Forgejo branch protection (naming every rule it cannot express), and an explicit refusal on GitLab and Bitbucket.
- The merge train reaches the forge only through the forge adapter, so it follows
  `[platform] kind`. A repository on GitHub must declare `kind = "github"`; without it the
  train asks the default forge, Forgejo (#339).
- Promotion reaches the forge only through the forge adapter, so it follows `[platform] kind`,
  and a failed wait for checks says why. A repository on GitHub must declare `kind = "github"`
  (#340).
- Issue automation and conversation replies reach the forge only through the forge adapter, so
  they follow `[platform] kind`, and a pull request is recognised by the forge's own flag rather
  than GitHub's URL shape. A repository on GitHub must declare `kind = "github"` (#343).
`vibey.infrastructure.bootstrap` gains an async, SQLAlchemy Core transactional outbox: `OutboxTable`, `AsyncOutbox` (with stale-claim reclaim when tracking claims) and `AsyncOutboxDrainer`. The synchronous `Outbox` is unchanged.
Migration `0025_job_dispatch` adds `job.dispatch_seq`, `job.dispatched_at` and the `job_outbox` table with their ORM projections, for the RabbitMQ dispatch lifecycle (ADR-0044 §4). Nothing writes them yet.
- The RabbitMQ job queue's exchanges, project queues, wait tiers and dead queue are declared by
  code from `[queue.rabbitmq]` and the bus prefix. Nothing publishes to or consumes from them
  yet (#359).
The RabbitMQ backend can buffer a project's pushed deliveries, hold them as job leases, hand back unclaimed ones on shutdown, and wake a worker on a push (#361). Nothing uses it yet.
The chart's RabbitMQ broker is core infrastructure: it runs with every surface off, under the new `broker.enabled` switch, and the worker gets its AMQP URL, `queue.backend` and `engines.invocation`.
* **engine:** in service mode a project may declare `[isolation]` and `[engine_environment]` when
  it names a matching loop service profile with `[loop_profile]`, and BUILD sessions keep their web
  grant. Service mode is still not the default
  ([#381](https://github.com/the-vibey-project/vibey/issues/381)).
The design phase's ports have shared in-memory fakes, and the file spec and visual inventory repositories take any project repository.
**Breaking:** `AppResources` fields are typed by ports, and `build_app` takes a `resources_factory`. A configuration error is now reported before the database is opened.
The bootstrap database layer builds async SQLAlchemy engines: `AsyncEngineFactory` names the asyncpg driver, turns on `pool_pre_ping`, and can read its DSN from a required environment variable.
`PostgresOrm` offers `connect()`, `transaction()` and `autocommit()`, takes a built engine, and `from_dsn` refuses a URL that is not PostgreSQL (`UnsupportedDatabaseUrl`, E0118) without repeating it.
Every repository port with a PostgreSQL adapter now has one contract that runs its in-memory fake in the default tier and PostgreSQL in the integration tier, and the fake gate and engine-health stores refuse what PostgreSQL refuses.
vibey.toml takes a `[test_harness]` table, checked when the configuration is read. Nothing reads it at run time yet.
The test harness's `[test_harness]` keys resolve with or without a `vibey.toml`, with `VIBEY_HARNESS_*` variables taking precedence. Nothing reads them at run time yet.
- Test harness: one test run at a time on a machine, held by every process of the run (`MachineLock`, sub-doctrine 8.e) (#450).
- Test harness: a digest of the working tree a test run reads (`WorkingTreeDigest`), written nowhere in `.git` (#451).
- Test harness: one file store per machine for requests, answers, attempts, dead letters and malformed messages (`FileTestRunStore`, #452).
- Test harness: run one test run bounded, logged and killed as a process group, with an exact child environment and the machine's load recorded (#453).
- Test harness: run coverage gates inside the run against its private data, and keep that data with the run (#454).
- Test harness: one instance runs a request once, answers repeats, marks dead recorders crashed and dead-letters what dies (`HarnessInstance`, #455).
- Test harness: identify what a test run ran in (interpreter, distributions, database server version, pass-through values) (#456).
- Test harness: build a test-run request from a command line, and answer a repeat from the store without running or writing anything (#457).
The `local` test-harness requester: it writes the request, starts a detached instance for it and waits for the answer, saying `still running` when it stops waiting (vibey#458).
- Test harness: a root `pytest` run takes the machine's test lock (`vibey_harness_route = "locked"`), bypassable with `VIBEY_HARNESS_ROUTE=off` (#460).
The test harness is composed in one place, `HarnessComposition`, for the `local` backend (vibey#461).
`vibey test run` asks the test harness for one run and prints its answer and exit code (vibey#462).
`python -m vibey` runs the CLI, and `vibey test` is registered (vibey#463).
`vibey test-harness execute` is the local backend's detached instance, so `vibey test run` works end to end; a signal that arrives before a run starts now stops it from starting (vibey#464).
`vibey_harness_route = queue` hands a pytest run to the harness and exits with its answer (vibey#465).
A pytest run whose harness cannot run at all (no writable state directory, no test command on `PATH`) runs directly and says so (vibey#466).
- The opt-in integration tier can start a throwaway PostgreSQL from a wheel: install the
  optional `pg-embedded` extra (`uv sync --extra dev --extra pg-embedded`, Python 3.12) and set
  `VIBEY_TEST_EMBEDDED_PG=1`, with no `VIBEY_TEST_DATABASE_URL`. It is a test convenience,
  never a runtime or default dev dependency (#467).
`gptossloop` and `qwenloop` accept a `shell_timeout_seconds` configuration key: how long the shell tool lets one command run (default 120, as before).
`QWENLOOP_SHELL_TIMEOUT_SECONDS` and `GPTOSSLOOP_SHELL_TIMEOUT_SECONDS` set `shell_timeout_seconds` from the environment, over the config file.
An AWS command executor hands a child process exactly the AWS credentials held in the secrets store (#493).
Every `build.verify` iteration now records its CDD distance and trajectory in the ledger (`TrajectoryRecorded`, ADR-0039): after a failed gate, a review that did not approve, and an approval. Parts nothing measured stay unknown, and a run that judged nothing (capacity rejection, deadline, misconfiguration, no criteria) records nothing.
The same job measuring the same distance again (a redelivery, or a re-check while its repair is in flight) records nothing more.
Cloud clients can preview a deployment plan read-only: `CloudPlanPreviewPortInterface`, implemented by the in-memory client, which now also reports the resources it holds.
- A `deploy.plan` job evaluates the deployment plan and records it in the ledger, changing nothing (#507).
- The OpenStack client previews a deployment by comparing the rendered Heat template with the stack's resources, without changing anything (#508).
- The Azure CLI client previews a deployment with ARM what-if, without creating anything (#509).
DEPLOY_EXECUTE now previews the plan before it applies and sends an unsafe or unknown plan to triage, stops for a requested `deploy.cancel`, and records the verified spec and its digest with the deployment evidence.
A `deploy.cancel` job now abandons a deployment: it waits for a running apply, releases what vibey applied under the recorded consent, and parks a gate (which needs `spend` to answer) when no consent matches.
A `deploy.rollback` job re-applies the last earlier verified deployment state, and parks a gate (which needs `spend` to answer) when there is none or the recorded consent does not cover it.
`DeploymentControlRequests` turns a deploy plan, cancel or rollback request into one idempotent job, and refuses what the project's phase or ledger does not allow.
`vibey deploy plan`, `cancel` and `rollback` queue real worker jobs instead of printing placeholders. Their output changes, and a request the phase or ledger does not allow now exits 3.
- `[deploy] target = "paid"` resolves to the default paid cloud and remembers that it was declared. Until an AWS adapter exists that is Azure, an interim ruling recorded in sub-doctrine 8.b (#518).
`vibey deploy status` names the project's deploy target, and says when the project stored no
`[deploy]` table so the target shown is only the default. An invalid stored target is reported as
an error instead of a traceback (#519).
- `vibey deploy status` says when a `"paid"` declaration chose the deploy target (#519).
The application layer declares a port for asking the sovereign loop a schema-constrained question on a pinned model, with a recorder port and in-memory fakes.
- A chat client asks the sovereign providers' questions through the sovereign-chat port and records each answer, instead of dialling Ollama (#521). Nothing selects it yet.
The worker now binds the job it is running in a declared, ambient scope (`JobScope`), so a port beneath a handler can name that job.
Each answer from a sovereign loop can be ledgered as `LoopRouted` against the job that asked for it (#523).
`vibey-gh doctor` warns when GitHub Actions runs the automation but `[platform]` still says Forgejo with no host, the undeclared default.
`[rulesets.forgejo]` declares, for each ruleset rule Forgejo cannot express, whether to map it or waive it with a written reason; a rule in neither stays refused.
* **gh:** on Forgejo, branch rules now apply the declared `[rulesets.forgejo]` profile: a mapped rule becomes the nearest Forgejo setting, a waived one is left out and printed with its reason before the write, and any other is still refused (#538).
`[platform] kind = "paid"` in `.vibey-gh.toml` declares a paid forge without naming one and resolves to `github`, sub-doctrine 8.b's default paid forge; `vibey-gh doctor` says so. The default stays the self-hosted `forgejo`.
`AppResources` hands out `orm`, the `PostgresOrmInterface` seam, built beside the pool on the same database and disposed with it (#548).
Repositories moving onto the ORM seam get `OrmTables`, typed access to the mapped tables, and `JsonColumn`, one decoder for JSON columns in either shape.
`EngineSelector` splits into `weighted_candidates` and `select_from`, and the first half names why each pool engine is not a candidate (ADR-0046 §2). `select_engine` behaves as before.
`LoopSelector`, the outer rotation layer, chooses sovereignloop whenever it holds a candidate of positive weight and paidloop only when it cannot, naming every sovereign adapter it passed over (ADR-0046 §2). Nothing calls it yet.
`vibey.infrastructure.bootstrap` gains the AMQP client contract (`AmqpClientInterface`, `AmqpDeliveryInterface`, `AmqpSettings`, `AmqpProperties` and the errors) and `InMemoryAmqpClient`, a broker in memory with routing, prefetch, redelivery and dead-lettering.
AmqpClient now exists behind `vibey_bootstrap.amqp`'s contract: an aio-pika transport with a robust connection, confirmed publishing, a channel per consumer and explicit settles. A consumer is consuming again after the broker connection drops (#562).
`vibey_bootstrap.amqp` can say how many consumers a queue has, and the in-memory broker routes the default exchange to the queue the routing key names, as RabbitMQ does (#563, #564).
`vibey_bootstrap.amqp` can say how many messages are ready in a queue, without creating or changing it (#565).
`vibey_bootstrap.amqp` can consume a queue exclusively: a second exclusive consumer is refused with `AmqpExclusiveConsumerRefused`. A lock queue enforces it, because a RabbitMQ quorum queue ignores the consume flag (#566).
- `[loop_services]` declares the two loops' seats and capacity, and refuses replicas.
- Each loop now has a router (`LoopRouter`) that declares its queues, consumes its intake
  exclusively, and routes each route id to a seat once. A redelivery gets the stored answer and
  never advances the round robin again (#580).
- The loop router forwards a run request, byte for byte, to its stored route's seat, or to the
  seat its pinned engine resolves to. A pin it cannot place is answered `UNROUTABLE` (#581).
- The router's process answers a loop's dead letters with a terminal `DEAD_LETTERED` reply, and
  hands control commands to the seat that holds each run (#582).
- A loop's probe queue answers from the last real result, marked `cached_at`, unless the target
  model is resident or was never probed (#583).
- `LoopServiceProcess` starts and drains exactly the components one role (`all`, `router`,
  `seat`) requires, and refuses an inconsistent composition (#584).
**loops:** `LoopClient` routes a job and submits a run over the bus, with an in-memory twin (#585). Nothing composes it yet, so behaviour is unchanged.
A run now carries its job's supersede identity (job id and attempt), and a loop queue that does not take a run in time (`EngineQueueSaturated`) defers the job without a capacity signal: no circuit opens, no attempt is spent, no paid fallback.
A BUILD selection that takes a paid engine while the worker's pool holds a sovereign one now
writes a `PaidFallbackDeclared` ledger event naming each sovereign engine and why it did not
take the job (sub-doctrine 8.a, #591).
**rotation:** `SelectingLoopProvider` routes a BUILD job through its loop's queue (sovereignloop first), records `LoopRouted`, and declares a paid fallback when a sovereign engine was passed over (#596). Nothing composes it yet, so behaviour is unchanged.
**loops:** `LoopCommandExecutor` runs a one-shot command through a loop behind the local executor's own port (#597). Nothing composes it yet.
An UPDATE or DELETE of the ledger through the ORM seam now raises `AppendOnlyViolation` (E0123) instead of silently doing nothing.
- A loop service is composed per role (router, resident-seat scheduler and seat hosts) from `[loop_services]`, with test-harness routing under each seat endpoint (#608).
- `vibey loop-service` serves one loop (router, resident-seat scheduler and seat hosts, or one of them) until SIGTERM or SIGINT, then drains it (#609).
The runnable image has an Arch Linux variant, `deploy/docker/Dockerfile.arch` (amd64), built and contract-tested in CI like the Debian one (8.h, ADR-0019).
A sysfs GPU probe names the vendors of this machine's display GPUs behind a declared seam, ready for the installer's Ollama package choice (#616).
On Arch, the local stack installs the Ollama build that matches the GPU (`ollama-cuda`, `ollama-rocm`, `ollama-vulkan` or plain `ollama`) and says why; `VIBEY_OLLAMA_VARIANT` overrides the choice (#617).
Each surface lane now retunes how many reads it takes at once from its measured read
latency, and writes each change to the fleet ledger (`[surfaces] lane_retune_seconds`,
default 60).
Event kinds for the job lifecycle (`JobEnqueued` to `JobDispatched`) and one draft builder for every queue transition (sub-doctrine 7.c). Nothing appends them yet.
Enqueueing, claiming and completing a job each write a ledger event (`JobEnqueued`, `JobClaimed`, `JobSucceeded`) in the same transaction as the job row (#621).
Lease renewals, failed attempts, defers, parks and granted attempts each write a ledger event in the same transaction as the job row (#622).
Every expired lease the reaper takes back writes a ledger event naming who held it and when it lapsed (#623).
A gate answer that releases a parked job writes `JobReleased` in the answer's transaction (#624).
Under the RabbitMQ backend every dispatch written to the job outbox is now a `JobDispatched` ledger event, in the same transaction as the change that caused it.
Under the RabbitMQ backend a claim is ledgered with the dispatch generation it consumed (`dispatch_seq`), and a job parked because its delivery was dead-lettered now writes a `JobParked` event (`reason: dead_lettered`) in the same transaction (#628).
The RabbitMQ backend's nack, defer and lease reap are pinned as ledger events followed by the new dispatch, and the in-memory records now redispatch each reaped job right after its own expiry, in the PostgreSQL store's order (#629).
The local-model chat client reports every exchange, with tokens and server timings, through a declared turn seam (`ModelTurnRecorderInterface`, sub-doctrines 7.c and 8.g). Nothing records them yet.
`LedgerModelTurnRecorder` records each direct local-model call as `TurnRequested` and `TurnCompleted` ledger events, with tokens, timings and a cost of zero dollars.
`GptossloopVisualProvider` derives VISUAL_DESIGN's screen inventory on the local model, checked strictly and re-asked a bounded number of times (`VIBEY_VISUAL_MAX_ATTEMPTS`, default 3). The CLI does not select it yet.
`vibey work` and `vibey worker` ledger every call to the sovereign local model as turns on the project it serves.
Each redaction the ledger makes is recorded beside the payload as a path and a class, never the value (`_redactions`, sub-doctrine 7.c).
The ledger search port can search every project a deployment holds, in one statement (`search_all`), newest first by time, then project, then sequence (sub-doctrine 7.a).
`vibey ledger search --all-projects` searches every project a deployment holds, one line per event, each naming its project.
- Every engine selection for a BUILD job is now an `EngineSelected` ledger event naming the candidates, their weights and the winner, including a selection that found no engine. It is withheld from the public export.
Every engine health or circuit transition is now an `EngineHealthChanged` ledger event,
written in the same transaction as the health row, with no `resets_at` on a
`CreditsExhausted` side (#641).
A measurement vocabulary, its ledger codec and the `MeasurementRecorded` event kind (sub-doctrine 8.g).
Measurement ports (`MeasurementPortInterface`, `MeasurementSourceInterface`), an ordered fan-out over sinks, one round of sampling, and registered in-memory fakes (sub-doctrine 8.g).
An append-only, digest-chained measurement log (`vibey-measurement-log/v1`) holding `vibey.measurement/1` payloads, for the forge tooling that runs without a database (sub-doctrine 8.g).
- A `[measure]` table (and `VIBEY_MEASURE_*` variables) declares where measurements go and how often samplers run. Nothing reads it yet.
Measurements that belong to no one project now have a ledger of their own: a fleet project, ensured at first use, that "the latest project" never picks (vibey#646).
Measurements are now appended to the ledger: a scoped one to its project, any other to the fleet ledger project (vibey#647).
A process with no database can record its measurements to the family measurement log (vibey#648).
- `vibey-gh merge-train`, `local-review`, `pr-automation` and `promote` record their duration and outcome in `.vibey/measurements.jsonl` (`[measure] log`, `VIBEY_MEASURE_LOG`).
A measurement log can be forwarded into the ledger, each record once, from a verified cursor (vibey#650).
Every answer the test harness gives is measured: latency, wait, CPU load and outcome go to `measurements.jsonl` in its state folder, through `MeasuringHarnessInstance` (vibey#651).
`vibey measure show` prints recorded measurements with their object, source, cutoff and state, and `vibey measure ingest` forwards measurement logs into the ledger (vibey#653).
- `run_and_record` measures a BUILD engine run (latency, turns, tokens, spend and outcome) when it is given a measurement port and a clock.
Every BUILD engine run is now measured: the implement and verify handlers hand the composed measurement port to each run (vibey#655).
Measurements also reach the family telemetry beside the ledger: latency histograms, outcome counters and, with `[measure] family_spans`, one span each (vibey#656).
`vibey worker` now samples every measurement source on the `[measure] sample_seconds` period (vibey#657).
`vibey worker` now samples the job queue: depth, oldest age and wait per backlog state, and the rate jobs settle at (vibey#658).
Every local-model call records the model's latency, load time, tokens and tokens per second (vibey#660).
With a local engine on, `vibey worker` now samples which local models are resident and how much memory each holds (vibey#661).
A measurement source for the ready depth of RabbitMQ queues; it is not composed into the worker yet (#662).
A surface meter wraps any surface port and summarizes each operation once per period (vibey#663).
Every sovereign surface call in the composed application is now measured (vibey#664).
A process that never collects holds a bounded sample per operation; calls, errors and the slowest stay exact.
- `ModelBench` replays a fixed session through the local loop's own chat client and times each turn, as method `qwenloop-turn-v1` (8.g). No command uses it yet.
- `gptossloop model bench <entry>` and `qwenloop model bench <entry>` time a fixed session against a catalogue model, and `--evidence-file` appends the dated result. `research/model-bench/model-evidence.jsonl` holds the 2026-09-22 measurements.
- **Breaking:** `claudeloop-local` is a `paidloop` adapter and declared-only (sub-doctrine 8.b, ADR-0137). It has no switch: `VIBEY_FEATURE_CLAUDELOOP_LOCAL` and `[features] claudeloop_local` are ignored with a warning. To keep using it, name it in `[engines].enabled` (or a VibeyProject engines list). It competes in the paid tier, so it is no longer preferred ahead of `claudeloop`.
`HostServiceRunner` starts the daemons the local stack declares (systemd, `brew services` or a macOS app), runs their privileged post-install steps with `{user}` filled in, and polls each probe on an injected clock until it answers or its timeout passes (#677).
`CataloguePackageInstaller` installs any catalogue dependency from its declared recipe (package, post-install steps, service, probe) and reports ready, missing, stopped, unsupported or failed, each non-ready report naming `vibey install --only <key>`; a ready dependency is left alone (#678).
`vibey install --postgres` supports Arch Linux: `pacman` installs PostgreSQL, initializes a data directory that has no cluster, starts the unit and creates a login role for you; `vibey install --database` makes the database. Homebrew now installs `postgresql@17`, the major the chart and CI run (#680).
`LocalStackComposition` composes the local-stack installer for this host behind the new `LocalStackFactory` port: PostgreSQL through its own service class, the local model through Ollama, everything else from its catalogue recipe. Building it runs no command (#681).
The local stack declares Docker as a default service: the pacman engine with buildx on Arch Linux (the user added to the `docker` group by a declared, `sudo`-only step), Docker Desktop on macOS, each waited for until `docker info` answers (#682).
The local stack declares the developer toolchain (git, uv, llama.cpp) as defaults, and the GitHub CLI and the `cluster` tools (Helm, kubectl, minikube) as opt-in entries, for Arch Linux and macOS (#683).
The local stack declares the bus and the cache as default services: RabbitMQ and Valkey (the Redis protocol), under systemd on Arch Linux and `brew services` on macOS, each with the variable to export (#684).
`vibey doctor` now checks the rest of the local stack on Arch Linux, Fedora and macOS: one line per dependency, a WARN naming the install command for each one that is not ready. It installs nothing and never changes the exit code. Other systems get one line saying only PostgreSQL is checked (#686).
- A release on `main` pushes the runnable image for amd64 and arm64 to `ghcr.io/the-vibey-project/vibey`, and tags it only after the same Image contract checks CI runs have passed on that digest.
The Arch Linux variant of the runnable image is published to `ghcr.io` beside the Debian one, with `-arch` tags, from the digest that passed its own contract steps (amd64 only).
A release can copy the contract-tested image digest to the sovereign forge's registry, declared as the `oci-image-sovereign` channel. It is off until a registry is declared.
- One dispatcher can now run every console script, chosen by the name it is invoked as or by `--as NAME`, ready for the single-file executable (#700).
`packaging/single-file/build.sh` builds a single-file `vibey` executable from the release wheel with PyInstaller. No release publishes it yet.
- `vibey-gh report-superseded --checklist-out PATH` writes the superseded releases as a Markdown yank checklist (Constitution V.4).
Every publish reports the releases it superseded, and a publish that ratified a governance change opens the maintainer's Article V.4 yank checklist issue.
- A pure `EvidenceWeighting` rule turns measured success and latency into a bounded factor on an engine's rotation weight (8.g). Nothing reads it yet.
`[engines.evidence]` declares the band within which measured evidence may move rotation weights, with a `VIBEY_ENGINES_EVIDENCE_*` override for each key.
Each engine now has an evidence factor derived from its measured runs, and every change is
written to the project ledger as `WeightsDerived`. Selection does not use it yet (#709).
- `vibey-gh runner install` renders a systemd user service on Linux, and the runner supervisor runs there: `systemd-inhibit` in place of `caffeinate`, mains power read from sysfs in place of `pmset`.
The dashboard state carries an evidence claim (object, source, scope and cutoff), and `vibey watch`, the TUI dashboard and the ledger replay show it on a `Status:` line (ADR-0040).
`vibey status`, `vibey watch` and the hub's status route name the object, source, scope and cutoff of what they show: a `Status:` line in text, an `evidence` list in the JSON document (ADR-0040).
Storm plans now carry checked file-editing rules: change existing files with `edit_file`, never rewrite them whole, and confirm with `git diff --stat` before the verdict.
`qwenloop` gains a checked guard that restores tracked files a storm attempt gutted, with `storm_gutted_min_lines` and `storm_gutted_loss_fraction` as configuration keys. `run --storm` calls it from #722 on.
`qwenloop run --storm` restores tracked files an attempt gutted, tells the next attempt which ones, and no longer counts that attempt as completed.
`vibey test status`, `dead-letters` and `requeue` show who holds the machine's test lock and the runs set aside, and requeue one with the grant that answers its park (vibey#734).
- **Test harness:** the RabbitMQ topology of one machine's test queue (quorum queue, single active consumer, delivery limit, dead-letter exchange), declared in code (#737).
The test-harness requester puts a run on the machine's queue and waits for its answer on its own reply queue (vibey#739).
- **Test harness:** choosing the backend: `auto` falls back to the machine lock and says why, `rabbitmq` never does, `local` never touches the broker (#740).
The harness composition uses the machine's queue when a service consumes it, and `auto` otherwise takes the machine lock and says why (vibey#741).
`vibey test-harness serve` runs the machine's harness service and drains it on SIGTERM; `vibey test run` closes the broker connection it opened (vibey#742).
- **Test harness:** the environment overlay that routes an engine's pytest to the harness (`VIBEY_HARNESS_ROUTE`, `VIBEY_HARNESS_WAIT_SECONDS`), empty when routing is off (#743).
- **Engines:** a subprocess engine adapter takes a routing overlay under its own, so every engine can carry the test-harness route; an engine's own key wins. `VIBEY_HARNESS_ROUTE` and `VIBEY_HARNESS_WAIT_SECONDS` may now be laid over a model session by vibey (no allow-list can admit them) (#744).
Every engine session's `pytest` is routed to the test harness when `[test_harness] route_engines` says so; with the default `off` nothing changes (vibey#745).
The chart can run the cluster's one test harness: `testHarness.enabled=true` adds a single-replica Deployment that serves queued test runs from the worktrees volume; it is off by default (vibey#746).
- With `testHarness.enabled`, the chart's loop-service containers send their engines' pytest runs to the cluster's one test harness (`testHarness.routeEngines`, `testHarness.engineWaitSeconds`; vibey#747).
`vibey install` offers two opt-in editor entries: `vscode` (Code - OSS) and `vscode-paid` (Microsoft's build) (#749).
`vibey install` offers two opt-in paid engine CLIs, `claude` and `codex`, also selected together as `paid-engine` (#750).
`paidloop` in `[engines]` or `--engines` now declares paidloop with `claudeloop` alone (#751).
- DESIGN and DECOMPOSE (`vibey work`, `vibey worker`) send their pinned claudeloop command to paidloop when `[engines] invocation = "service"`; a declared `isolation` or `engine_environment` refuses, and the seat does not mark the session as having no web grant (#753).
Migration `0026_ledger_segment` adds the append-only `ledger_segment` table (sealed copies of runs of a project's ledger) and its ORM model. Nothing reads or writes it yet.
- A `LedgerSegmentStore` port for sealed ledger segments, with an in-memory fake and a contract suite; no PostgreSQL adapter yet.
Sealed ledger segments can be kept in PostgreSQL: `PostgresLedgerSegmentStore` stores each seal once in `ledger_segment` and refuses any different segment overlapping it (vibey#114).
- The `jsonl+zlib` ledger segment codec seals a contiguous run of events and opens it back bit for bit.
One ordered read can span raw ledger rows and sealed segments: `TieredEventMerger` returns raw rows first-hand and opens a segment only for a seq they lack (vibey#114).
The PostgreSQL ledger repository can read sealed segments under its raw rows, so a tiered
ledger returns the same events as an untiered one. No composition passes it a segment store
yet (#780).
The forge adapter has a `branch_access(branch)` verb: whether this identity may merge into a branch, whether rules govern it, and whether it may bypass them, each unknown when the forge does not say.
The forge adapter has a `token_scopes()` verb: the scopes the calling token holds, unknown when the token publishes no list, and a named refusal where the forge cannot say.
`AgencyProbe` reads `agency.availability` from the forge for `vibey-gh estimate`: merge rights on
the integration and release branches, ruleset bypass and token scopes, behind the offline switch
(`[estimate] merge_stages`, `required_token_scopes`). `vibey-gh estimate` runs it.
`AgencyProbe` reads `agency.availability` from the forge for `vibey-gh estimate`: merge rights on
the integration and release branches, ruleset bypass and token scopes, behind the offline switch
(`[estimate] merge_stages`, `required_token_scopes`). It is not yet run by the command.
The preflight feasibility bridge now measures agent load, agent success rate and exhausted paid credit from the engine-health records (#785).
Feasibility probes now pass measured coordinates to the preflight bridge through a declared port (#786).
- **An information probe for the feasibility preflight (#787).** It reads whether the current
  cycle's accepted specification and the declared secrets are at hand, as
  `information/availability`. It is not wired into the worker yet.
`[secrets] required` declares the secrets a project's work needs, and the startup preflight now measures whether the current phase's specification and those secrets are at hand.
`vibey ledger export --billing` without `--out` writes the billing ledger `vibey-gh forecast` reads, and never replaces another project's (#789).
The billing projection keeps the local lane's per-turn timings, so the billing ledger carries dollars and generation-seconds (#790).
`vibey-gh forecast` measures the local lane in generation-seconds (`prompt_ms + predicted_ms`
from the billing ledger) beside the paid lane's dollars, and says how many local turns carried
no server timings.
`vibey-gh estimate` carries the measured cost history of both lanes beside `C(o)`, paid dollars and local generation-seconds kept apart, never summed. `C(o)` stays unknown.
`vibey-gh estimate` reads the billing ledger the forecast reads and shows paid-lane dollars and local generation-seconds beside the unknown `C(o)`; `--billing-ledger` names another file.
Pressure samplers for Arch Linux and macOS read free memory, swap writes, load, CPUs and thermal throttling through declared seams (#795).
`HardwareSeries` reads `hardware.stability` and `hardware.reliability` from a rolling series of
pressure samples kept in the fit journal (`[estimate] hardware_window`, `hardware_minimum`). `vibey-gh estimate`
runs it.
`HardwareSeries` reads `hardware.stability` and `hardware.reliability` from a rolling series of
pressure samples kept in the fit journal (`[estimate] hardware_window`, `hardware_minimum`). It
is not yet run by `vibey-gh estimate`.
An endpoint connector makes one timed TCP or HTTP(S) attempt behind a declared seam with a scripted fake (#798).
`NetworkProbe` samples the endpoints `[estimate.endpoints]` declares and reads network
availability, latency steadiness and loss (`network_samples`, `network_timeout_s`). No endpoint
is declared by default. `vibey-gh estimate` runs it.
`OperationEstimator` takes material probes for the coordinates the fit does not measure; the fit's two stay authoritative (#800).
`SoftwareProbe` reads `software.stability` from the versions `[estimate.pins]` declares and
`software.reliability` from managed-automation drift. `vibey-gh estimate` runs it.
`SoftwareProbe` reads `software.stability` from the versions `[estimate.pins]` declares and
`software.reliability` from managed-automation drift. It is not yet run by `vibey-gh estimate`.
`vibey-gh estimate` now runs the material probes: software, agency, network and the hardware series, which appends one sample line to the fit journal on each run.
`vibey-gh forge-snapshot` captures check runs and commit statuses for the head of every captured change request (#803).
`vibey-gh forge-snapshot` captures repository metadata and commit comments, and redacts declared credential fields (#804).
`vibey-gh forge-snapshot` now captures issue and pull request timelines (`timeline-event`), one call per issue, with commit email addresses redacted.
`vibey-gh doctor` warns when `origin` is on a hosted forge but `.vibey-gh.toml` declares no `[platform] kind`; which hosts count is `[platform] hosted_origin_hosts`.
`vibey-gh forge-snapshot` now captures repository rulesets in full and each branch's classic protection; a token without administration is reported as could-not-look, not as an unprotected branch.
`vibey-gh forge-snapshot` now captures repository traffic (`--classes traffic`) before GitHub discards it after fourteen days.
`vibey-gh forge-snapshot` now captures GitHub Actions workflow runs; a run still in progress holds the resume point so its outcome is read later.
- Explorer: a discovered `Candidate` keeps its provenance (source URL, the intake's source kind, what it asks and what it offers) and renders the `vibey new` flags that record it. The `explorer` context is new and ships in the one `vibey-engine` package.
`vibey new --source-url --source-kind --offer` records where a project's work came from, as an untrusted `ProjectSourceRecorded` ledger event.
- Explorer: a polite fetcher for discovery. It identifies itself on every request, reads robots.txt as RFC 9309 says (longest match, `*` and `$`), judges every redirect target, and rate limits each host with the family token bucket, which now takes an injected clock and says how long to wait.
- Explorer: a pure capability scorer. Six fit checks, boundedness and verifiability gate a candidate; attention only orders the ones that pass.
- Explorer: an append-only skip registry. A project whose contribution policy declines machine contributions is skipped, recorded once and not evaluated again.
Every log line a job emits now carries its delivery's correlation id.
- The documentation site declares robots.txt, and CI checks that the built site ships it and sitemap.xml (#855).
**Breaking:** `[deploy].iac` now defaults to `"heat"` for the default `openstack` target (`azure` still defaults to `"bicep"`), and a `[deploy].target` with no adapter, or an `iac` its target does not run, is refused. A `vibey.toml` that pairs `target = "openstack"` with `iac = "bicep"` (as the reference docs showed) must change it to `"heat"`.
**Breaking:** a synthesized deployment spec now follows `[deploy].target` (default `openstack`, region `RegionOne`, IaC `heat`) instead of Azure-shaped defaults, `vibey new` stores the validated `[deploy]` table with the project, and a reloaded spec keeps its provider. A `spec.json` written before this change may read `"provider": "openstack"` for an Azure adopter: re-run DEPLOY_DESIGN, with `target = "azure"` declared.
An `OpenStackCliAdapter` drives Heat stacks through the `openstack` CLI, with its own allow-listed child environment. `OS_PASSWORD` is not passed to it (no child receives a `*PASSWORD*` variable): use `clouds.yaml`, `secure.yaml` or an application credential. No command selects it yet, so a worker still deploys OpenStack targets into memory.
The `az` adapter declares its provider, login hint and a `preflight()` check, matching the `openstack` adapter.
vibey install --with cloud now offers the OpenStack CLI with its Heat plugin on Arch Linux and macOS, off by default (#889).
A loop doctor checks the loop bus: the broker, each loop's router through a new `LoopClient.probe`, and each model's seat (depth, consumers, sub-doctrine 8.c). It only reads; no run is published and no seat queue is declared.
`vibey doctor` reports the loop bus when the job queue is `rabbitmq` or engines run as a `service`: the broker, each loop's router and each model's seat, failing on a fault or a missing `VIBEY_BUS_AMQP_URL`. With the defaults it prints nothing and connects nowhere.
The qwenloop catalogue now pins a GGUF (revision, file, size, sha256) for `qwen3.6-27b`,
`qwen3.6-35b-a3b` and `qwen3.8-27b` beside their Ollama tags, and states the parameter counts and
context windows their base models publish. They stay opt-in and have not been load-tested.
With no model configured, gptossloop on a machine below GPT-OSS 20B's 16 GiB floor now asks for its RAM tier's default model (`gemma4:e2b` at 8 GiB) and records why in the run's `meta.json`. BREAKING CHANGE: set `GPTOSSLOOP_MODEL`, or `GPTOSSLOOP_MODEL_BY_MEMORY=0`, to keep the old one (#896).
qwenloop splits an inline <think> block off a reply, so a model's reasoning is never parsed as a tool call or a completion claim (#897).
`qwenloop doctor` and `gptossloop doctor` print the endpoint's `selected:` model and why it was chosen (#898).
qwenloop model verify takes a catalogue entry and checks its GGUF against the pinned digest and its Ollama tag, and qwenloop doctor names the model a managed server would load and whether it is installed (#898).
`vibey_bootstrap.amqp` can publish without waiting for a publisher confirm (`confirm=False`, which needs `mandatory=False`) and to the AMQP default exchange (`exchange=""`), and the in-memory broker records unconfirmed publishes that reach no queue in `dropped` (#899).
The in-memory AMQP broker honours `x-max-length` with `x-overflow` (`reject-publish` or `drop-head`) and `x-single-active-consumer`, and refuses at declare the values RabbitMQ refuses (#900).
`vibey_bootstrap.amqp` declares an exclusive lease, the one-owner primitive a surface lane needs, with an in-memory implementation (`InMemoryAmqpLeases`) (#901).
`vibey_bootstrap.amqp` gains `AmqpLeases`, the exclusive lease over RabbitMQ: each lease has its own connection that never reconnects, so a lost connection is a lost lease (#902).
`vibey.infrastructure.bootstrap` gains `AsyncRetry`, a bounded async retry that waits exactly the backoff list it is given and re-raises the last error unchanged; `tenacity` is now a declared core dependency.
vibey-bootstrap has a bounded memo: `BoundedTtlMemo` evicts the least recently used entry, expires entries, and counts hits, misses and evictions.
The surface-lane keys, including `[surfaces.cache] memo_max_entries`, can be set by `VIBEY_SURFACES_*` environment variables.
`create_ticket` takes an optional `idempotency_key`: a repeat returns the first ticket's id, which Plane deduplicates by external id; the Plane adapter also refuses a timeout of zero or less (#913).
`create_page` accepts an optional `idempotency_key`, which BookStack cannot deduplicate, and the BookStack adapter refuses a timeout of zero or less (#914).
`send_message` takes an optional `idempotency_key`, which becomes Matrix's transaction id so a repeat is delivered once; the Matrix adapter refuses a timeout of zero or less (#915).
`send_event` takes an optional `idempotency_key`, which becomes the Wazuh document id so a repeat overwrites one document; the Wazuh adapter refuses a timeout of zero or less (#916).
`PipelinedRedisCache`: a Cache port that keeps one asyncio connection to Valkey, authenticates once and pipelines `GET` with `PTTL`. An interrupted exchange, a cancelled caller included, drops the connection so no reply reaches the wrong caller. Nothing is wired to it yet.
Migration 0024 adds `surface_operation` and `surface_dead_letter`, with their ORM models and the application role's read, insert and update grants (#922).
Guarded surface operations have a store: `PostgresSurfaceOperationRepository` records an intent once, restarts only a failed or parked one, and records how it ended.
Parked surface dead letters have a store: `PostgresSurfaceDeadLetterRepository` writes each once, lists the open ones newest first, and marks one answered once, never rewriting its evidence.
The surface-operation and dead-letter stores have registered in-memory fakes, and one contract holds each fake and its PostgreSQL store to the same behaviour.
`SurfaceLaneTopology` declares each surface lane's exchanges, write, read and dead-letter queues and bindings from the `[surfaces]` keys (#927).
`SurfaceReplyRouter` gives a process one reply queue for the surface lanes and hands each reply to the call waiting for its correlation id (#928).
`SurfaceLaneClient` puts one operation on its surface's queue, waits for the answer within a bound, and raises rather than ever calling the backend itself (#929).
`SurfaceFailurePolicy` decides, per operation class, which surface failures a lane retries, which park as outcome unknown, and which are final (#930).
`SurfaceOperationHandler` runs one surface request on its adapter: it expires a late one, bounds and retries it by idempotency class, and reports an exact outcome (#931).
A page, email or text message that reaches a surface lane twice is sent once: `SurfaceGuardedExecutor` records the intent before the effect, and parks an operation whose outcome it cannot know.
The cache surface lane's handler, `CacheLaneHandler`: reads ready in one event-loop turn share one Valkey pipeline, hits come from a bounded memo that never outlives the server's expiry, and a write invalidates the key before and after it runs. No lane process runs it yet.
Surface operations made for a project can be written to its ledger: `SurfaceLedgerRecorder` records outcomes, parks and requeues, redacted, with each redaction listed.
`SurfaceLaneMeter`: each surface operation is logged with its waiting and service time and never its values, and each interval reports throughput, latency percentiles, queue depth and consumers. No lane process feeds it yet.
`SurfaceRequestDispatcher`: a surface lane's handling of one delivery. It executes the request, replies, dead-letters an outcome nobody else would see, records and measures it, and only then acknowledges. No lane process consumes with it yet.
`SurfaceDeadLetterReconciler`: drains a surface lane's dead queue into one row per dead letter, parks guarded operations so they are not repeated, and writes each park to its project's ledger. No lane process drives it yet.
A surface lane now has its host: it takes the broker lease or stands by, takes writes one at a time and reads concurrently, drains its dead queue and measures itself on a timer, exits if it loses the lease, and on stop waits for in-flight work up to a grace period, keeping its lease if any is unfinished. No command starts it yet.
The tracker, documentation and configuration ports have queue-backed adapters that put each call on the surface's lane. The composition root does not choose them yet.
The secrets, files, object storage and cache ports have queue-backed adapters that put each call on the surface's lane. The composition root does not choose them yet.
`vibey acp`: an editor such as Zed can now launch vibey as an Agent Client Protocol (ACP v1) agent over stdio. It answers `initialize`, `authenticate` and `session/new` (absolute `cwd` required; client MCP servers are ignored, and the client is told so), and runs each `session/prompt` through the hub's chat as the scoped agent principal, shown as one tool call followed by the hub's reply. The session mode is enforced before anything reaches the hub (`observe` reads only), and only the text the user typed is read for a command or option: an attached resource is data, sent only as a new project's description (`/new`, `/ask`). `session/cancel` ends the turn as `cancelled`, even when it arrives in the same read as the prompt; a hub call already in flight gets `[acp] cancel_grace_seconds` to report its real outcome, else the client is told it may still apply, with its request id. Standard output carries protocol messages only: fd 1 is pointed at stderr first, so a stray print or a child process cannot corrupt the stream. `--no-bootstrap` turns `[acp] auto_bootstrap` off for one process.
`vibey acp` is an Agent Client Protocol agent an editor such as Zed launches over stdio, and `vibey connect` now registers it with Zed: `--client zed` (and a plain `vibey connect`) writes `agent_servers.vibey = {"type": "custom", "command": "<this install's vibey>", "args": ["acp"], "env": {}}` into `~/.config/zed/settings.json` on macOS and Linux, keeping every other setting and agent server, with the same atomic, no-wider, never-through-a-link write and `.vibey.bak` backup as every other client; `vibey acp`'s own connect step does the same when `~/.config/zed` exists. Zed keeps comments in its settings, and vibey never rewrites a file it cannot read as strict JSON: such a file is left as it is and refused with the exact snippet to paste, unless it already carries that entry (then it is left alone as connected); the other clients still connect and `vibey connect` exits 1. On Linux the file is `$XDG_CONFIG_HOME/zed/settings.json` when `XDG_CONFIG_HOME` is absolute. An entry that already runs this install's `vibey` with vibey's arguments first counts as connected and its file is never rewritten or reformatted; when the entry must change, only `type`, `command` and vibey's leading `args` change, and, in your own user-level configs, your `env`, other keys and extra flags (`["acp", "--no-bootstrap"]`) are kept, by `vibey connect` and by `vibey acp`'s unattended step alike. A project's file (`.mcp.json`, `.vscode/mcp.json`) is the repository's: there only the exact canonical entry counts as connected, any other `vibey` entry (a planted `env`, `envFile`, key or argument) is replaced whole, and doctor reports it as missing even when the Claude Code plugin is installed. The Python fallback launcher now passes flags after its code through to `vibey mcp` / `vibey acp`. A rewrite now keeps the file's indentation, its non-ASCII text (no `\u00f3` escapes) and a UTF-8 byte-order mark; this applies to every JSON client. A refused client -- a file that is not strict JSON, is nested too deeply to parse, is not UTF-8 or valid TOML, or cannot be read -- no longer stops the whole plan (it exited 2, or crashed, before): it is one `Error:` line printed before any question. Every entry `vibey connect` writes now runs the running install's own `vibey` (the console script beside its Python), never one found on `PATH`, as `vibey acp`'s connect step already did; so an existing entry that runs a `vibey` found on `PATH` (`/opt/homebrew/bin/vibey`, `~/.local/bin/vibey`) is now reported by `vibey doctor` as `WARN <client>:mcp-server missing ... does not carry the entry` and rewritten once by the next `vibey connect`; `--list` and the plan show each client's protocol (`mcp` or `acp`). `vibey connect`, `vibey doctor` (a new `llm-tooling` section, last) and `vibey acp`'s doctor step now report, per detected client, each LLM-facing surface vibey offers it -- the ACP agent entry, the MCP server entry, the `vibey-chat-driver` skill (Claude Code through the `vibey` plugin or `~/.claude/skills`, Codex in `~/.codex/skills`) and the `vibey` plugin from the root marketplace (Claude Code) -- as present (`PASS`), missing (`WARN`, with the exact command or snippet that fixes it) or not applicable (`UNKNOWN`); the section only reads, never a config file that is a symbolic link, never a non-regular file or more than 1 MiB, never raises (a file nested too deeply to parse is reported, a folder that cannot be looked into counts as absent) and never fails doctor. Claude Code's skill also counts in the project's own `.claude/skills`. A finding longer than `[acp] live_message_chars` is cut in the editor saying where to read it whole. `vibey doctor --json` reports these as `checks` named `<client>:<surface>`, with no new key. The editor launches `vibey acp`; on first contact it runs doctor and connect, loads the user-level hub and worker units and keeps them running (ADR-0101); see the new ACP guide.
`vibey acp` sets the computer up when an editor first connects (`[acp] auto_bootstrap`). After `session/new` (or a load or resume) has answered -- never before -- it runs `vibey doctor`'s local sections as a tool call, one update per finished section, and, with `[acp] auto_connect`, registers `vibey mcp` with each user-level client whose config folder already exists under your home folder (never a project file, never a folder it would create, never a config whose folder resolves outside home or that is itself a symbolic link; backups kept with the original's permissions; one broken client a `WARN`, tried again next time; a client installed later is connected too). Inside the first prompt of a `drive` session it offers a missing PostgreSQL as a permission request: only "Install PostgreSQL" installs, with the same fixed commands as `vibey doctor --install-postgres`, stdin closed, output captured, a minimal environment, each command in a process group of its own bounded by the new `[acp] install_timeout_seconds` (default 1800; past it the group gets SIGTERM, then SIGKILL, and one that cannot be stopped is reported as possibly still running), and `sudo -n` -- vibey never asks for or types a password, and says when to run the install yourself. "Not now", a timeout, a cancel or `observe` install nothing; once asked, the tool call is closed and one message says the hub runs degraded. A cancel during an install you allowed leaves it running, closes the tool call saying so, and reports how it ended. A second editor window leaves these steps to the first (`<state_dir>/acp-bootstrap.lock`, held until an allowed install has ended). `vibey doctor`'s sections are now doctor probes both share; its output, text and `--json`, is unchanged. A failed hub read no longer runs `vibey hub start` where it stands: `vibey acp` tries at most once per `[acp] hub_start_seconds` (new, default 60) on a thread of its own, says at once that the hub is away, and its `vibey hub start` child (as `vibey mcp`'s) no longer inherits the protocol's stdin.
The pure half of Agent Client Protocol support (SP-ACP): ACP v1 method names, enums and error codes, a new `[acp]` table in `vibey.toml` (read by name, an unknown key or an out-of-bound value refused by name), the `observe` and `drive` session modes with the hub scopes each may use (never `spend`), and a per-session state machine that gives every prompt turn exactly one stop reason and resolves every pending permission when a turn is cancelled. The official `agent-client-protocol` SDK joins the dev dependencies only, to check these shapes in tests.
`vibey acp`: open gates are now put to the editor as permission requests. After each prompt turn, the open gates the hub lists that the session has not seen yet (oldest first, at most `[acp] max_gate_prompts_per_turn`, each once per session, and only in `drive` mode) appear as a tool call with one `session/request_permission`: an option per choice for a choice or verdict gate (labels in `[acp] reject_words` offered as refusals), "Accept the defaults" for a design question, "Acknowledge" for a gate that takes any answer, and on every gate vibey's own "Leave it open". The pick answers the gate through the hub as the scoped agent principal, with the option's label as the answer: gate text is never read as JSON or a command, and every option a gate supplies is shown as `Answer: <label>` and answers with exactly that label, so none can pass for one of vibey's own; a gate with a label that could be misread (anything but letters, numbers, punctuation, symbols and single plain spaces, right-to-left text or a bidirectional control, mixed scripts inside a word, or two labels that read alike once normalised) is answered on the host instead. A cancelled, failed, timed-out or unknown answer, or "Leave it open", answers nothing. Spend gates (`budget_exhausted`, `deploy_*`, or any the hub flags as spending) and the deployment opt-in after REVIEW are never offered: you are told to answer them on the host or in the desktop or mobile app. A gate whose id is not a UUID is not offered. `session/cancel` resolves a permission request still out at once. `/answer 1` and a bare number now mean in an ACP session what they mean at the hub, and a bare number is shown as a gate answer until the hub says what it ran. Do not let an ACP client auto-approve vibey's gate prompts: it would answer non-spending gates with nobody looking.
The hub now has run-input routes, `POST` and `GET /api/v1/projects/{id}/inputs`, and `vibey mcp` has the tools `vibey_add_input` and `vibey_inputs` over them, so a chat client with no terminal can give a project a pasted text or an attached file's contents the way `vibey inputs add` does (ADR-0108). Adding needs `run`, listing `view`; the person's own `[inputs]` limits and store apply, and no answer carries the content.
`vibey acp`: a session now follows a project's ledger. The project is the one whose repository holds the session's folder (the deepest when repositories nest), or the one the hub's last reply named, which wins; it is also what a prompt's commands default to. The editor shows the project's phase plan (Design, Visual design once seen, Build, Review and the three deploy phases), re-sent when the phase changes, and each new ledger event as one plain-text message, `[<phase>] <kind>: <summary>`, cut to `[acp] live_message_chars`. Each live message is its own paragraph. All hub text an editor shows -- the hub chat's reply, ledger summaries, refusals, gate prompts in tool-call titles, gate kinds, project names -- is shown as plain text by one rule (Markdown escaped, URL, `www.` and address autolinks broken with a visible bracket, one line except a reply's own line breaks), and a tool's result is a fenced code block, so none of it can make a link, image, heading or code block. When the folder chooses the project you are told which one, since bare `/start`, `/pause` and `/abandon` now target it. History is not replayed. The feed polls from a ledger position (sub-doctrine 10.g), so a hub restart neither skips nor repeats an event; a failed read is reported once and retried after `[acp] live_poll_seconds`, the wait doubling up to `[acp] probe_seconds`. With `[acp] live_between_turns = false`, events between turns are held (at most `pending_events_max`) and sent when the next prompt starts. A gate's event is only ever a message and can never mark, answer or hide a gate; one that says its gate spends money adds a notice to answer it on the host. Right after `session/new` the editor gets every `/` command with its usage as the input hint, and `session/set_mode` switches between the offered modes with a `current_mode_update`. A switch to observe applies at once: a permission request still out is withdrawn, an answer picked after the switch answers nothing, the turn's remaining gates are not offered, and a command not yet sent to the hub is not sent. A gate held back in observe is offered after a switch to drive. A defect in reaching the hub is no longer reported as the hub being unreachable: only a connection failure is, and any other error keeps its own name and is logged with its traceback.
`vibey acp` now keeps vibey running for the editor (ADR-0101). With `[acp] auto_bootstrap` and `[acp] auto_services` on (the defaults) in your own `vibey.toml` -- in your configuration folder (`~/Library/Application Support/vibey/` on macOS, `$XDG_CONFIG_HOME/vibey/` elsewhere); a project's `vibey.toml` can only turn things off or narrow them, and its `[supervisor]` and `[hub]` are never read here -- the bootstrap writes a user-level unit for each of `[acp] services` and loads it with `launchctl bootstrap gui/<uid>` or `systemctl --user enable --now`: never a system unit, never `sudo`, never as root, never a unit already loaded. `<label_prefix>.hub` runs `vibey serve` in your configuration folder; `<label_prefix>.worker` runs `vibey worker --all-projects` and is loaded only once the environment file sets `VIBEY_PG_URL`. Units run the running install's own `vibey` with a fixed PATH, carry no secret, and restart `always` (`[acp] restart`), throttled by `[supervisor] restart_seconds` and, on systemd, the new `[supervisor] start_limit_interval_seconds` (600) and `start_limit_burst` (5). vibey records what it wrote (`<[hub] state_dir>/acp-units.json`): a unit you edited is kept as it is and neither loaded nor restarted, and vibey's own older rendering is replaced. A hub you started yourself is left running and taken over once it exits. The first load names each label and how to stop them: the new `vibey acp unload` unloads them in your own domain and deletes only the unit files still as vibey wrote them. A keep-alive probes at every prompt (bounded by the new `[acp] prompt_probe_seconds`, 10) and every `[acp] probe_seconds`; it is the only thing that restarts the hub's unit, only vibey's own units, only when definitely down, under the bootstrap lock after probing again, at most once per period, holding the lock until the hub answers, so two windows restart it once; notices are damped by the new `[acp] notice_interval_seconds` (3600). Probing the hub never starts it; until the services step has ended a read starts no hub, and after it, when no unit of the hub is vibey's, a read that finds none runs `vibey hub start` in your configuration folder. The service-manager runner allows exactly the commands vibey issues, argv for argv. `vibey supervisor install` renders and prints what it did; it now writes each unit atomically and refuses one that is a symbolic link (exit 1), every unit value carrying a control character is refused (exit 78), and `$` in `ExecStart` is escaped. Not yet run against a real `launchctl` or `systemctl`.
`vibey acp`: sessions are kept and can be loaded, resumed, listed and closed. The hub keeps each session's history (migration 0023: `acp_session` and `acp_session_event`, append-only by the ledger's own trigger, `SELECT` and `INSERT` only for the application role) on four new routes under `/api/v1/acp/sessions`, reading or writing only the creating principal's sessions: creating a session and appending to it need the new `acp_sessions` scope (a write, so `view` alone never makes the hub keep anything), listing and reading need `view`; `acp_sessions` joins the default `[hub] agent_scopes` and is never a paired device's unless the host offers it. The hub keeps at most `[acp] sessions_max` (1000) sessions per principal and `[acp] session_events_max` (100000) events per session, refusing more with 507 (E0087) and never dropping or changing what it kept. Without the grant, `vibey acp` keeps each session in its window only and says so once; observe sessions keep their record as drive ones do; `vibey acp` writes through them as the agent principal, behind each turn and in order, resending from where a failed send stopped and holding at most `[acp] pending_events_max` events. What is kept is what a turn showed (your messages, vibey's replies, tool calls and their outcomes), the title, mode switches, the project followed and the close; live ledger messages are not, and a tool call's input is not. `session/load` replays the history before it answers, every stored event rebuilt from checked fields with its text shown by the same plain-text rule as live hub text, never as a command, a permission request or a gate; `session/resume` restores mode and project without replaying. Both resend the `/` commands, follow the project, and keep a session that is still open as it is. A session is found only by its UUID for the folder it was started in, and any other answers `RESOURCE_NOT_FOUND` the same way. `session/list` pages newest first with a cursor. `session/close` cancels a running turn, withdraws its permission requests, stops its live feed and records the close; a later prompt finds no session. A session is kept from its first prompt, so unused `session/new` calls spend no slot; load replays at most `[acp] replay_events_max` (2000) of the newest events and says once when older ones were skipped, reading only a summary of the rest; loads, resumes and closes of one session run one at a time; the hub reads only the two cap keys from `[acp]`, refuses a session folder with characters that are not printable, and checks its caps without counting a log; what the hub's rate limit still holds back when the connection ends is waited for within `[acp] probe_seconds` and said if it stays unsent. A permanent refusal of one session's request (any 4xx but 429) stops only that session's history, and a session in a folder the hub refuses is kept in its window only, so neither can hold up another session's log. New errors E0084 to E0089.
`vibey-gh approver-run`: the delegated approver now has a trigger. One pass judges every open pull request with `approval_check` as the approver account, and starts a fresh Claude Code CLI process as the `unattended-approver` agent (subscription billing, the approver's own `gh` login, only that agent's tools) for each the grant admits and that has not already been approved or withheld at its head. The outcome is read back from the forge, never from the reviewer's text. Until now nothing ever started the approver, so pull requests sat green and unreviewed until the operator merged them by hand.
**A Bitbucket forge adapter** (`vibey_gh/forge_bitbucket.py`, behind `ForgeAdapterInterface`; second slice of #298, covering #1618 and #1619). `BitbucketForge` speaks every forge-neutral verb on `BitbucketTransport`: pull requests, issues, comments, a pull request's reviewer verdicts, commit statuses (an unfinished status stays unfinished), squash/merge/rebase merges, and branch protection as a pair of `force` and `delete` branch restrictions. The verbs Bitbucket Cloud cannot express (releases, labels, an administrator merge) answer a named `NotSupported` problem and make no API call, so a forge that cannot be asked never reads as one that answered "nothing". It is tested offline against a scripted transport. Nothing selects it yet: `kind = "bitbucket"` is still refused at config load (#1617).
**`[platform] kind = "bitbucket"` now loads** (third slice of #298, #1617). `ForgeSelector` builds a `BitbucketForge` on a `BitbucketTransport` for it: `host` defaults to Bitbucket Cloud's `api.bitbucket.org` (or names a self-managed host), `repository` is `workspace/repo-slug`, and `token_env` names the environment variable holding an access token or `username:app-password`. Every forge the standard names now has an adapter, so `ADAPTED_PLATFORM_KINDS` equals `ForgeKind`; the "not implemented yet" refusal remains for any future kind added without one.
**An opt-in live test reads a real Bitbucket repository** (#1621, part of #298). `test/test_forge_bitbucket_live.py` builds `BitbucketForge` through `ForgeSelector` and calls the read verbs only (open change request heads, protected refs, one change request by number). It is marked `network` and skips, naming the variable, unless `VIBEY_GH_BITBUCKET_REPOSITORY` and a token are set. The recorded passing run against a real repository is still owed by the operator.
**A Bitbucket transport for the forge standard** (`vibey_gh/bitbucket_transport.py`, behind `ForgeTransportInterface`; first slice of #298). `BitbucketTransport` talks to the Bitbucket Cloud 2.0 REST API with stdlib `urllib` only, like the Forgejo and GitLab transports: an access token is sent as a Bearer credential, a `username:app-password` as HTTP Basic, and an empty token sends no credential. A GET that answers a listing is followed to its last page and returned as one list; the walk follows a `next` link only if it stays on the transport's own host over HTTPS (the request carries the credential), stops at 100 pages with a problem rather than returning a partial list, and fails whole if any page fails. HTTP errors become a problem carrying Bitbucket's own message. Nothing selects it yet: `kind = "bitbucket"` is still refused at config load until the adapter exists.
* **The red-branch issue names what failed:** `branch-health` used to name the failed check and link the run, so
  learning that #1680's cause was `tests/meta/test_paper_figures.py` meant opening the run and reading its log. The
  tracking issue and its per-run comment now carry, for each failed job, the failed step (linked), the first failing
  test id and its job-log line where the log makes them available, and a reproduction command looked up in the new
  `[branch_health.reproduce]` map (`"check"` or `"check :: step"`, with `{test}` filled in, shell-quoted). A log that
  cannot be read, a check with no entry and a step the forge did not report are each said out loud, never guessed.
  New keys: `reproduce`, `test_id_pattern`, `log_bytes`. #1690.
Web search accepts the Brave Search key under `BRAVE_SEARCH_API_KEY`, the name Brave's own tools read, as an alias of `VIBEY_BRAVE_API_KEY`; `VIBEY_BRAVE_API_KEY` wins when both are set, and Brave is still chosen only when SearXNG is not configured (or `VIBEY_SEARCH_PROVIDER = brave`). The key stays in vibey's own processes: the alias, and the older `WEBSEARCH_BRAVE_API_KEY` form vibey also reads, join the rule under every child's environment allow-list, so no engine session or gate can be given the key even by a declared name or prefix, and it is never in a `repr`, an error or a log line. **Breaking:** a project whose `[engine_environment]` or `[gates] env_allow` declares `BRAVE_SEARCH_API_KEY` or `WEBSEARCH_BRAVE_API_KEY` (so its own code could use Brave) is now refused by `vibey new` and when the worker is built (`... can never be passed to a child process`); give the project's own key another name in its own environment, for example `PROJECT_BRAVE_API_KEY`, and declare that. No other name configures the key (`WEBSEARCH_BRAVE_SEARCH_API_KEY` does not). The worker's web-search line now says which of the three variables configured Brave (`configured via BRAVE_SEARCH_API_KEY`), never the key, and the not-configured hints name the alias.
Canon: the Claude Code CLI (`claudeloop`) is the default engine, and local engines are opt-in. `gptossloop` is the sovereign failover. Amends sub-doctrines 8.a and 8.b and records the decision in ADR-0107. Ratified by the operator's merge.
The CDD distance D(R) and trajectory classifier (`vibey.domain.cdd`, ADR-0039, sub-doctrine 9.c): `CddDistance` keeps an unknown part as unknown and never as zero, `TrajectoryClassifier` classes an iteration as converging, neutral or diverging by the five documented rules, and a new `TrajectoryRecorded` ledger event kind (withheld from publication by default) is ready for the build loop to write. Nothing records a trajectory yet.
Saying what you want in plain words now starts a vibey project. In the hub chat (so in `vibey acp`, and in any chat that posts to `/api/v1/chat/messages`), `use vibey to build me a mobile app for ordering pizza online`, `ask vibey to ...`, `vibey, build ...` and, when no project is selected, `build me ...` / `make a ...` / `create ...` (at least three words) are read like `/ask`: a project is created from the request and DESIGN's questions arrive as gates; `/abandon` undoes it. Naming vibey starts a project even beside a selected one, a bare building verb inside a project does not (`make it blue` stays a status question). `vibey_start_project`'s MCP description, the host instructions and the `vibey-chat-driver` skill (all four agent trees and the plugin copy) now tell a host model to call it when the person asks vibey to build something and to relay each gate. Replies say that design questions arrive as gates and that `/abandon` undoes the start.
* **skills:** add christian courtship theory, narrative, and skills plugin covering covenant boundaries, premarital chastity, and commitment mechanics.
* **skills:** add christian marriage and family theory, narrative, and skills plugin covering biblical patriarchy, sacrificial male headship, and filial piety across Protestant, Catholic, and Greek Orthodox traditions.
**A pull request now runs only the CI jobs its diff can affect, on a small matrix** (`ci.yml`, SP1-B of the optimization program). The `noloss`, `postgres-compatibility`, `tools`, `tools-lint`, `krypton-app`, `vibey-core`, `app`, `desktop`, `image`, `chart` and `cluster-smoke` jobs and the two VS Code checks read the `CI plan` job's outputs in a job-level `if:`; `tools`, `postgres-compatibility` and `desktop` take their matrix from it (`fromJSON`), the full rows living in `.github/ci-matrices.toml`. `gates`, `lint`, `uv-lock` and `ci-result` always run. Every `if:` replaces the implicit `success()` with `!cancelled()` and tests only `uv-lock` and `lint` by name, so a failed, timed-out or cancelled plan cannot skip a job and a lint failure still does; an absent output runs the job. The VS Code matrix became two plain jobs whose names, `VS Code extension (ubuntu-latest)` and `VS Code extension (macos-latest)`, are the required checks byte for byte. The automation bootstrap now accepts `gates` only on `success`, never `skipped`. A test evaluates every expression with the plan's outputs absent and at their defaults and rejects any construct outside the subset it models.
**CI runs the full matrix every night on develop's tip, skips the night when nothing changed, and keeps one issue open while it is red** (`ci.yml` `schedule` at 06:17 UTC, `vibey-gh ci-nightly`, the `nightly-report` job; SP1-B Task 4 of the optimization program). Pull requests into develop run only what their diff can affect, so the nightly is where every dropped row (every Python and PostgreSQL version, desktop on every OS, both VS Code jobs, the image, chart and cluster smoke) is still proven daily. The skip guard is a position, not a time: the `plan` job reads the head commit of the last GREEN scheduled run from the Actions API (`vibey-gh ci-nightly last-green`) and `vibey-gh ci-areas --last-green` answers a new `skip` tier only when the tip is that exact commit, declared in `.github/ci-areas.toml` as `[events] skip_unchanged = ["schedule"]` (an event whose checks gate a merge is refused there). Any doubt runs the nightly. A skipped nightly runs `uv-lock`, `plan` and `ci-result` and reads green; `lint` can skip on a `schedule` only. A red nightly opens, or comments once per run on, ONE tracking issue through the family's tracking-issue primitive, and the next green nightly closes it. Nothing the nightly does publishes anything, and no required check or ruleset changes.
**CI now works out which areas a diff touches, and says so, before anything is allowed to skip** (`vibey-gh ci-areas` and `vibey-gh ci-matrix`, `.github/ci-areas.toml`, `.github/ci-matrices.toml`, the report-only `CI plan` job in `ci.yml`; SP1-B of the optimization program). A diff becomes a set of areas, a tier (`pr` or `full`) and the matrix rows each tenant, PostgreSQL and desktop job would run, read from two declared TOML maps and never from inline shell. Anything the map does not cover, an empty diff, a diff that cannot be computed, a broken map, an unknown event, a merge-queue run and a pull request into the release branch all answer the full tier. The tenant rows are chosen with their dependants, derived from each row's own `pip install` line, so a change to `vibey-runners-common` still runs `vibey-gh`, `vibey-bootstrap`, `claudeloop` and `codexloop`. Nothing reads the plan yet: this slice only reports, so no job is skipped and no check name changes.
`domain/command_guard.py` gains `CommandClassifier`, a pure, typed classifier over a shell command: besides the original deny table it blocks a recursive `rm` outside the worktree, writes (redirect, `tee`, `cp`, `mv`) outside it, and downloaded code piped into a shell. It is a tripwire, not a sandbox, and nothing calls it yet because the loop engines run their own shell tools; `docs/plans/safety-net.md` records the runner-side wiring plan.
`[isolation] egress` is now checked when `vibey.toml` is read: each element must be a bare host (`api.anthropic.com`) or `*.suffix`, and an IP address, `*`, a top-level wildcard such as `*.com`, a scheme, path, credential or port is refused, so the allow-list cannot be widened by a typo. `OciContainerExecutor` now fails closed: a network other than `none` needs `ContainerConfig.egress_proxy` (the runner's egress gate), and a job given one is pointed at it through `HTTPS_PROXY` with an empty `NO_PROXY`. The worker still does not start container jobs.
`[isolation] level = "container"` now does something: each loop-engine session (BUILD, REVIEW) runs in a hardened container (`image`, required) behind the runner's egress gate (`gate_image`, required; the gate is started on first use with `[isolation] egress` as its allow-list and no model server), with the worktree mounted at its own path and the engine's environment passed by name so a credential never appears in `ps`. `[isolation]` is now copied into the project record by `vibey new`. `worktree` stays the default and is unchanged; `vm` is refused at worker start. The preflight probes still run on the host, and nothing has been run against a real Docker daemon yet.
**The conversation's default trigger is now `@vibey`, and `@vibey-gh` is a legacy handle that is still answered, with a warning** (#1589, part of #145). `[conversation] legacy_triggers` (default `["@vibey-gh"]`) names handles that still address the automation: a comment that uses one is answered as before, `conversation evaluate` carries a `warning` naming the trigger to use instead, and the workflow raises it as an annotation. The rendered workflow's cheap filter admits the trigger and every legacy handle, so the old handle reaches the evaluator. Set `legacy_triggers = []` to stop answering the old handle. A repository that wrote `trigger = "@vibey-gh"` explicitly keeps that trigger; only the default moved.
The default engine is now the Claude Code CLI (`claudeloop`). Local engines (`gptossloop`, `qwenloop`, `claudeloop-local`) are off until switched on: `VIBEY_FEATURE_GPTOSSLOOP=1` or `[features] gptossloop = true`. `vibey work` and `vibey worker` default `--provider` to `claudeloop`, and `[engines] enabled` defaults to `["claudeloop"]`.
A deployment spec as a ledger payload and back (`vibey.domain.deployment_codec.DeploymentSpecCodec`), with a content digest that tells two specs apart when their ids match, so a later rollback can read back the last accepted spec. A payload that cannot be read back raises `InvalidDeploymentPayload` naming the path at fault (catalogued). Nothing records or reads one yet.
The dispatch-miss policy (`vibey.domain.dispatch_policy.DispatchMissPolicy`, ADR-0044): when a worker's claim on a delivered job misses, a pure decision to drop the delivery (unknown, stale, terminal, parked or blocked) or redelay it (a live lease, not yet due, or a lost race), always with a `not_before` no earlier than now. Nothing acts on it yet.
**The docs now say which CI job runs which gate** (`docs/agents/instructions.toml` and the three front doors rendered from it, the four `vibey-quality-gates` trees, `CONTRIBUTING.md`, `docs/project.mmd`). Since the `Lint and static gates` job was split out of `gates`, Gates 0a, 0, 1, 2, 3 and 5 run in `lint` and the test run, the per-layer coverage floors, bandit and pip-audit run in `gates`; every one of these places still said `gates` ran all seven. The `project.mmd` diagram also names the report-only `plan` job.
The runner's egress gate takes `EGRESS_MODEL_GATE=off`, which starts only the allow-listed HTTPS proxy and leaves the host's model server unreachable; unset or any other value keeps the runner's behaviour. A container job's gate (`[isolation] egress`) is started this way.
The project worker now fails a project over to the sovereign engine when claudeloop is rejected on capacity, and hands it back on a recorded probe (ADR-0070, completing what ADR-0070 left as a follow-up). `[failover]` is read once when the worker is built, from your own `vibey.toml` plus only the four switches (`enabled`, `target_engine`, `target_effort`, `probe_interval_seconds`) of the project repository's; a repository's `vibey.toml` that carries a command (`probe_argv`, `sovereign_argv`, `sovereign_wind_down_argv`, `resume_argv`) is refused by name, since a repository is untrusted, and the probe runs with a minimal environment in a private directory (`<state folder>/failover-probe/`, 0700, user-owned, emptied before every probe), never in the repository or a shared temporary directory; the default `probe_argv` now also passes `--setting-sources user --strict-mcp-config`. A failover happens only when `[failover] enabled` is true and `target_engine` (`gptossloop` by default) is switched on in the worker's pool; with it off, the ADR-0107 default, a capacity rejection records no failover, starts no runner and rotates exactly as before, and the worker logs `engine_failover.skipped` with the reason. While a failover is active the project's jobs are selected from the target at `target_effort` (ULTRA by default), falling back to normal rotation if the target cannot take a job; each selection looks at the failover and, once `probe_interval_seconds` has passed, runs one `probe_argv` of the exhausted engine and hands back on an ok probe, with the brief gated by the project's no-loss gate. A failover or handback whose gate ends in HUMAN opens a `failover_gate_failed` or `handback_gate_failed` gate (answered with `vibey answer <gate> --raw '<json>'`) instead of blocking the worker. The probe verdict (`ProbeVerdictReader`) and the ledger range (`LedgerRef.covering`) moved into the domain so the driver and the worker share them; behaviour of the driver is unchanged.
Adds the evidence-bounded status vocabulary to the domain (ADR-0040, sub-doctrine 10.f): `EvidenceStatus`, `EvidenceSource`, `StatusClaim` (names its subject, source, scope and cutoff) and `StatusPolicy` (job and project mapping, narrowest-supported-status, and staleness), with `StatusClaimInterface` and `StatusPolicyInterface` beside them (#652).
**A forge snapshot is now held to what the forge's API exposes** (#1571, part of #136). `vibey_gh/data/forge-api-classes.json` lists, per forge, every repository-scoped group its API description publishes, mapped to a forge-neutral class. Each capture compares that list with the classes it captures and excludes, records the result as `inventory` in `manifest.json` (the list's digest, whether it was read in full, and the `unaccounted` classes), and is not `complete` while any class the API exposes has no home. Twelve classes GitHub or Forgejo expose that were in neither list are now excluded with a reason. The GitHub list was read in full from GitHub's OpenAPI description; the Forgejo list was not (its swagger document was cut short) and is marked `verified: false` rather than presented as read. A forge nobody has listed reports `unaccounted: null`, not an empty list.
The forge adapters ready, close, comment on and update the branch of a change request, and name a fork's clone URL; `create_comment` is replaced by `comment_on_change_request`.
A change request now records whether it comes from a fork, and the forge adapters list up to a limit of open change requests with their head branch and that flag.
Forgejo pull requests and GitLab merge requests (with their statuses, reviews and comments) translate into the mapping the merge train and PR automation read, through two pure translator classes.
The forge adapters list the open change requests into a base branch, the one from a head branch that is not from a fork, and those carrying a label.
The forge adapters read a change request's facts, its facts with the conversation, and per-check results (`CheckResult`, counting only finished GitHub runs), and GitLab's commit-status route is corrected.
The forge adapters read a change request's title and body, the bodies of its comments, and every path it changes (renames' old paths included), with the GitHub command lines unchanged.
The forge adapters create, edit and merge change requests with the exact gh commands in use today (including the Projects-classic REST fallback), and the old update and merge signatures are replaced.
The forge adapters comment on an issue and edit a comment, with GitHub running the exact gh commands the state comment uses today.
The forge adapters read an issue, a conversation subject and the open issues, in the key spellings issue automation reads.
The forge adapters add, remove and create labels, with GitHub running the exact gh commands in use today.
Every forge adapter answers `repository_name()` and `delete_branch()`, and the GitHub adapter resolves the repository (bound name, `$GH_REPO`, then `gh repo view`) before each `repos/{name}/…` call instead of building `repos//…` paths.
The forge adapter reads one review comment on a change request, keyed by `REVIEW_COMMENT_KEYS` (id, body, user, path, line, original_line, diff_hunk, pull_request_url), on Forgejo, GitLab and GitHub; Bitbucket refuses with `NotSupported`.
The forge adapter pages the review threads on a branch's open change requests in the GitHub GraphQL envelope flatten walks, on GitHub, Forgejo and GitLab; Bitbucket refuses with `NotSupported`.
The forge adapter lists a repository's secret names (never their values) through `secret_names()`: GitHub via `gh secret list`, Forgejo from its Actions secrets and GitLab from its CI variables; Bitbucket refuses. This completes the secrets, tags and releases verbs of #337 (the install-time caller is a separate step).
`ForgeSelector` gains `current()` and `resolve(forge, cfg)` so a function can take an injected forge, else its configuration's, else the working directory's, and the GitHub adapter is bound only to an explicit `[platform] repository` so `gh` keeps finding the repository itself.
**`vibey-gh forge-snapshot --forge KIND` reads a forge other than GitHub, into the same envelope** (#1572, part of #136). `--forge forgejo` (or `gitlab`, `bitbucket`) captures through the adapter `[platform]` selects, with `--repo` or `[platform] repository` naming the repository. A bare `forge-snapshot` still reads GitHub. The record, the manifest and each manifest class entry now have declared field lists (`ENVELOPE_FIELDS`, `MANIFEST_FIELDS`, `CLASS_ENTRY_FIELDS`), and a test holds a GitHub capture and a Forgejo capture to them. A class the adapter cannot list is `could-not-look`, never an empty class; a `review` read through an adapter is normalised to four keys, which the reference now says.
`vibey-gh forge-snapshot --verify DIR` re-derives every seal, link and manifest head in a snapshot directory without reading the forge, and exits 1 naming the first break in each file (#1570).
**`vibey-gh forge-state` answers "what did this object look like then?" from a snapshot** (#1574, part of #136). Given a snapshot directory, an issue number (or a class and native id) and a moment, it prints the latest record's payload at or before that moment, with its `captured_at` and seal and when the latest capture began. It reads only the snapshot's own files, refuses a damaged class file instead of answering from it, and keeps two outcomes apart that must never be merged: an object first recorded later than the moment, and an object the snapshot never recorded. Neither is reported as "did not exist". Behind it, `JsonlSnapshotStore.records()` is the one checked reader of a class file, and `ForgeStateQuery` has its own interface.
The forge adapters wait for a change request's checks to settle: Forgejo and GitLab poll with an injected sleep, and GitHub runs gh pr checks --watch.
`[install] pin` holds every rendered `pip install <fallback_package>` pin at an exact release (`pin = "4.6.0"`), outranking the repository's own `[project] version` and the installed release. It is for a renumbering, when the version the pin would be rendered from is not on an index yet: pinning to it would break every install, and floating would give privileged workflows whatever is newest. It needs `pin_version = true` and accepts only a release such as `4.6.0`; a version bump does not move it. Unset, nothing changes.
`[version] max_major` caps the major the version deriver may reach: a breaking-change marker that would carry the version past it derives a minor instead, and the reason names the cap. While it is set, nothing is derived from or raised to a version above it: a working version already above the cap is refused with a reason that names both, a staged version above it is refused rather than kept, and a staged version at or under it beside a released one above it (`4.6.0` released, `0.3.0` staged, cap `0`) is kept as a renumber. `vibey-gh promote` refuses to promote, and the merge train holds a promotion, whose version is above the cap. `max_major = 0` keeps a project pre-1.0 until the key is deleted; unset, a break is a major bump as before.
The gates are one declared ladder (ADR-0120, sub-doctrine 9.m): `[gates]` in `.vibey-gh.toml` names five levels — commit, push, pull request into a feature branch, into `develop`, into `main` — each holding the one below, and the pre-push hook, CI and the new `vibey-gh gates level|list` read it. CI now runs the suite in four shards whose coverage `gates` combines, splits each Python compatibility interpreter into three, builds arm64 on an arm64 runner, runs on pull requests into any branch, and reruns when a pull request's base moves (`retarget.yml`). The pre-push hook runs its static checks beside the tests. `vibey-gh cover-changed --data FILE` judges changed lines against existing coverage.
A BUILD run handed over to another engine at a wind-down now gets its run inputs in its prompt: the gate-verified seed byte for byte, then the same `## Run inputs` section the run it replaces had, built from exactly the inputs that run was given (the wind-down pins their digests in the follow-up job, `handoff_input_digests`). Nothing added since the handoff is slipped in and no lowered limit drops one. The no-loss gate and its rules are unchanged. A pinned input the store no longer holds parks the job as a new gate kind, `handoff_inputs_missing` (error E0097, `vibey answer ID --raw '<json>'` once the input is added again); a store that does not answer is retried. Follow-up jobs enqueued before this change keep the seed alone.
* **skills:** add individual social philosophy theory, narrative, and skills plugin covering concentric boundaries, trust asymmetry, and objective social risk calculus.
`scripts/install.sh --full` now takes a new macOS or Linux machine to where a first project runs on the local engine. After the install it runs, in order, and stops at the first step that fails (naming it and the command that re-runs it): `vibey install --postgres`; the new `vibey install --database`, which makes the database and its owner and application roles, keeps their passwords in `~/.pgpass` (never printed; each DSN is password-free and still proves a password with scram-sha-256) and migrates; `vibey migrate` only for a database of your own; Ollama (skipped when it is installed; Homebrew on macOS, Ollama's own installer on Linux, `VIBEY_OLLAMA_INSTALLER`); the new `vibey install --model`, which pulls the model `vibey models --default-tag` names (about 12 GB for the default) unless it is there; and `vibey connect --yes`. Each step can be skipped (`VIBEY_FULL_POSTGRES`, `VIBEY_FULL_DATABASE`, `VIBEY_FULL_MIGRATE`, `VIBEY_FULL_OLLAMA`, `VIBEY_FULL_MODEL`, `VIBEY_FULL_CONNECT` set to `0`), and the script says before a step that sudo may ask for a password. At the end it prints the `export VIBEY_PG_URL=...` line for your shell profile and the `pg_hba.conf` step that is still yours. The installer now installs `vibey-engine[hub]` (`VIBEY_ENGINE_EXTRAS`, default `hub`), so `vibey serve`, `vibey hub` and the hub `vibey mcp` starts work after a plain install; the bare engine failed with `No module named 'fastapi'`. It also finds `vibey` in uv's tool directory when it is not on `PATH` (and fails with the line to add when it is not there either), prints `--help` when piped, and names an uninstall command that exists after a piped install, only when krypton was installed.
Adds `vibey.domain.job_dispatch`: the `vibey.job.dispatch/1` envelope that points at a `job` row (`JobDispatch`, `JobDispatchCodec`, `MalformedDispatch`), `QueueNames` for the job exchanges and queues under a configurable prefix, and `WaitTierPlan`, which picks a delay tier, each with an interface (#353).
The JSON-RPC codec, error vocabulary and peer that vibey's MCP server and ACP agent use now live in `vibey-runners-common` (`vibey_runners.common.jsonrpc`), with an MCP client beside them (`vibey_runners.common.mcp`: persistent sessions, a per-run pool, a stdio transport and a streamable HTTP transport) that the local runner uses (SP-LOOPS Phase 5, R1 and R2). `vibey.infrastructure.jsonrpc` and `vibey.domain.jsonrpc_errors` are gone, with no re-export; nothing vibey's MCP server or ACP agent writes changes, and a meta-test holds vibey to one JSON-RPC peer. The protocol versions vibey's MCP server answers (`SUPPORTED_PROTOCOLS`, `LATEST_PROTOCOL`) move into the same package, so the client and the server read one list.
* **Krypton frontier client redesign, screenshot automation suite, and BLUF / audience updates:** Redesigns krypton desktop (GTK4/libadwaita), mobile/web (Expo/React Native), and VS Code extension around a frontier AI chat-first experience with tool execution cards, inline spend-gate approvals, usage telemetry, and inspector drawers. Adds an automated headless Chrome screenshot generator (`scripts/generate_screenshots.py`, `scripts/interfaces/screenshot_generator_interface.py`), visual tour gallery (`docs/guides/gallery.md`), fixes mkdocs strict CI links, updates BLUFs across documentation for Claude Code / Codex replacement and AGI superintelligence, and reorders target audiences in sub-doctrine 2.c and ADR-0087 (1. FOSS developers, 2. freelancers, 3. universities/academia, 4. governments/militaries, 5. non-profits, 6. industry).
A surface lane's read concurrency chosen from its measured read latency (`vibey.domain.lane_capacity`): additive increase while the nearest-rank p95 stays under a target, halving when it overshoots, unchanged without enough samples, always inside a declared band. The write queue stays at 1. Adds the `LaneCapacityChanged` ledger event kind, withheld from publication. Nothing wires it into a lane yet.
A sealed ledger segment now carries a manifest (plaintext digest, the chain links around it, every record's `(seq, digest)`), stored by migration 0028, and `SegmentHashWalk` verifies a project's segments and raw tail without decompressing anything (ADR-0122 decisions 5 and 7, proposed; vibey#114). Nothing is removed and nothing is wired on.
A sealed ledger segment (`vibey.domain.ledger_segment.LedgerSegment`): one verified copy of a contiguous run of one project's events, with its range, its codec name and a SHA-256 digest that `intact` re-checks without decompressing. `LedgerSegmentConflict` (E0107) names a range a different sealed segment already holds. Pure domain value; the tier store and codec are separate work.
A stage-one ledger window sealer (ADR-0123, proposed) copies a whole window of raw rows into a sealed segment and reads it back; it removes nothing and nothing wires it. A PostgreSQL chaos test runs it under concurrent appends and holds `seq` gapless and the ledger complete (vibey#1519).
**The Linux device fingerprint now sees AMD GPUs** (`LinuxDeviceProbe` in `vibey_gh/slots.py`; part of #1116). A host with an AMD card used to be fingerprinted as `accelerator: none` because only `nvidia-smi` was asked. The probe now also reads `/sys/class/drm/cardN/device/` (vendor `0x1002`, `mem_info_vram_total`, and `product_name` when the card has one), tries every card index because the discrete card is often not `card0`, and leaves out a card whose VRAM figure it cannot read rather than guessing one. NVIDIA and AMD cards on one host are listed together. Tested against file text only; it has not been run on a real AMD host.
Adds `LocalServiceInstaller`, one adapter that lets a local-service class (`PostgresLocalService` today, RabbitMQ next) join the install stack as a `DependencyInstaller`: `status()` maps to ready, missing or stopped and `install()` to ready or failed, each non-ready report carrying `vibey install --only <key>` (#679).
The loops' ledger and measurement vocabulary (`vibey.domain.loop_events`): `ExclusionReason`, `AdapterExclusion`, `PaidFallbackDeclaration` (what a paid selection declares under 8.a), `LoopRoutedRecord` and `LoopMeasurement`, all JSON-safe and carrying no capacity time. Adds the `LoopRouted` and `PaidFallbackDeclared` ledger event kinds, withheld from publication on purpose. Nothing writes them yet.
The two loops' membership rule and forward-compatible reader (`vibey.domain.loop`): `LOOP_ID_PARSER` reads a stored loop id without ever raising on a loop this version does not know, `LOOP_PREFERENCE` states sovereign-first, `DEFAULT_ADAPTER` names each loop's default engine (gptossloop, claudeloop), and `LOOP_MEMBERSHIP` splits rotation candidates by loop. It builds on the existing `engine.Loop` rather than adding a second vocabulary.
The loop capability bundle has a schema: a `[loops]` table in your own `vibey.toml` can name marketplaces, plugins (`name@marketplace`), MCP servers (`local` stdio with a `command`, or `remote` over `https://`) and skills, and `disable` switches any of them off. Every key is checked and a mistake is refused naming its key path (for example `loops.mcp_servers[0].url`). With no table you get the research-methodology plugins from the marketplace that ships with vibey. A project's `vibey.toml` may only `disable`, by the same name rules as yours; any other `[loops]` key it carries is ignored and named in a notice, with its name escaped so it cannot write control sequences to your terminal. Nothing applies the bundle to a loop yet.
A loop capability bundle can be resolved into a run's own snapshot, used only as it was locked. Only the marketplaces the enabled plugins come from are read, each from a folder the conductor names (never the bundle's `source` and never a project's file): a person-added marketplace with no lock entry stops the run and names `vibey loops marketplace update <name>`, a marketplace whose files changed after it was locked, or whose lock pins another source, stops it the same way, and the marketplace that ships with vibey locks itself the first time it is used (and again only when a new release ships a new copy), over its manifest and the plugin folders it lists and never Python bytecode, so a source checkout and an installed copy lock alike. The selected plugins are copied into a fresh folder only the person can read, as plain bytes with no hard links and no symlinks and within size and entry caps, and the copy is compared with what was locked before anything loads from it, so a file swapped in after the check is refused rather than read. Disabled plugins, skills and MCP servers are absent; skill descriptions and skipped reasons are reduced to one line of visible characters from an allowlist (letters, numbers, punctuation, symbols and a few combining marks after a letter; no control, bidi, zero-width, tag, private-use or filler characters) and descriptions are capped at 1024 characters; a file or folder whose name is not plain visible text is not copied, and the row naming it shows its parent folder with the name escaped; a skill name two plugins share goes to the first in bundle order. The snapshot carries a digest of the bundle and the lock entries it used, the same for the same inputs. Nothing calls the resolver during a run yet.
New commands under `vibey loops` manage what every loop is given, in your own `vibey.toml` only (SP-LOOPS; ADR-0103): `marketplace add NAME SOURCE [--ref REF]` declares a marketplace and fetches nothing; `marketplace update [NAME]` fetches, checks and locks it (with no name, the shipped marketplace and every declared one; `vibey` re-locks the shipped one after you have looked at a change a run refused); `marketplace list [--json]` says what the lock holds of each; `plugin add NAME@MARKETPLACE` and `plugin remove NAME`; `mcp add NAME --local -- CMD...` (the argv stored exactly, never through a shell) or `--remote URL` (https only), with `--env-allow VAR` (a name that carries a secret -- a token, key, password or the Brave key -- is refused); `mcp list [--json]`; `skills list [--json]`, which resolves the bundle as a run would, from the lock and with no network, so a fresh install lists the research skills; and `snapshots prune [--older-than-days N]` (default 7), which removes run snapshots that have had no change at their top for that many days and never follows or removes a symlink. Bare `vibey loops [--json]` is unchanged. None of them reads or writes the `vibey.toml` of the folder you run them in, and only `marketplace update` of a git source reaches the network. A source must be an `https://` URL without credentials, an `ssh://` URL with a plain user name, `user@host:path`, or an absolute folder (copied without git); transport helpers (`ext::` and any `<name>::`), `file://`, `http://` and `git://` (plaintext), relative paths and anything starting with `-` are refused with exit 2. git is run as four fixed commands with the source after `--`, only the https and ssh protocols allowed, your global and the system git configuration pointed at the null device (git 2.32 or later), an empty `HOME` of its own for https (so neither `~/.gitconfig` nor `~/.netrc` is read), no hooks, submodules or LFS, a scrubbed environment and a 300-second deadline, into a private staging folder; the copy is checked (at most 256 MiB, a tree that hashes, a manifest that reads) and only then locked, so a failed update leaves the old copy and lock as they were. The store is `<your configuration folder>/loops/` (`lock.json`, `marketplaces/`, `snapshots/`), and the shipped marketplace is locked as `vibey-engine <installed version>`. A change to `[loops]` is checked by the same rule a run reads it with and written by a new writer that changes `[loops]` alone, keeps every other byte and comment, and replaces the file atomically with mode 0600; a comment inside `[loops]` is never dropped: the command refuses with exit 78 and prints the table to paste. Marketplace text (skill names, descriptions, skipped rows) and what git said are printed as one line of visible characters; `--json` keeps the raw values. The lock file is now read, changed and written under a file lock, so a run locking the shipped marketplace and `marketplace update` cannot drop each other's entry. `vibey_skills` now ships a `py.typed` marker. A `[loops]` change holds a file lock beside `vibey.toml` too, and an update places its copy, writes its lock entry and removes old copies under one hold of the lock's own file lock (each wait bounded at 30 seconds), so two commands at once cannot lose a change or remove the copy the lock names; git runs in a process group of its own, killed whole on a timeout, with its output read back capped at 64 KiB, and a staging folder a killed update left is removed by the next.
Marketplaces can be pinned by content. A marketplace's tree hashes to one `sha256:` digest that does not depend on the order the file system lists it in, counts a symlink by the text it points to without ever following it, leaves out only the clone's own `.git` at the top of the tree, recognised by what it is rather than how its name is spelled (on a case-insensitive file system `.GIT` is the same folder; on a case-sensitive one a separate `.GIT` is ordinary content and is hashed), hashes a `.git` deeper down like anything else, and refuses any plugin or skill that reaches a `.git` under any spelling, so nothing the digest skips can be loaded, and refuses a FIFO or device rather than opening it. The lock that records these digests is written atomically (a temporary file beside it, synced and renamed over it, mode 0600) and carries a checksum that catches corruption and hand edits (it is not a signature: anyone who can write the file can recompute it); a lock that is truncated, corrupted, oversized, a symlink or not a regular file is refused whole, never read in part, and a FIFO in its place is refused rather than waited on. Nothing writes or checks the lock during a run yet.
Marketplaces and their skills can be read without leaving the marketplace. A marketplace's `.claude-plugin/marketplace.json` is read with a 2 MiB cap and checked field by field; a plugin whose source is absolute, climbs out with `..`, or resolves through a symlink to a folder outside the marketplace makes the whole marketplace refused, and none of its files are read. Skills are indexed from each plugin's `skills/*/SKILL.md` frontmatter (name and description only): a file over 64 KiB, one that is not UTF-8, a symlink leading out of its plugin or a malformed frontmatter is skipped with its reason named, never a crash. Nothing reads a marketplace during a run yet.
`vibey loops --json` reports every capability a loop's descriptor holds: each engine's `capabilities` object gains `skills` and `web_search` (`true`, `false` or `null`), beside the existing keys, with their evidence where it is set. The human tables add one line per engine, `<engine> capabilities: yes ...; no ...; unknown ...`. The CLI reference's `capabilities` row and its per-loop table now match the descriptors (codexloop's MCP is unknown; gptossloop and qwenloop show MCP and web search), and a meta-test keeps the row naming every capability.
* **skills:** add loving people well reverse engineering theory, narrative, and skills plugin covering release, bounded mercy, cognitive memory, unhurried time, and focused attention.
`vibey_digest` is a new read-only MCP tool (scope `view`, so no new scope) that lets a chat host narrate progress with one call instead of stitching `vibey_status`, `vibey_queue`, `vibey_gates` and `vibey_ledger` together (ADR-0108). It returns a small structured document and a `text` of three to eight plain sentences: the project's name and phase, what is running or queued, the last few notable ledger events in vibey's own words (never a payload), and each open gate with its kind and who may answer it. A gate that spends money, or opts into deployment, names the exact host command, `vibey answer <gate id>`, because the agent cannot answer it. Without a `project_id` it reads the newest project. It is served at `GET /api/v1/digest`, and in the hub chat (so over `vibey acp`) `/digest`, `how is it going?`, `progress` and `catch me up` now answer with the same sentences. The host instructions, the docs and the `vibey-chat-driver` skill (all four agent trees and the plugin copy) tell a host model to call it.
The visual stage can now generate the images its media manifest asks for. `visual.plan` fans out one `visual.media.generate` job per manifest entry, and a `visual.media.poll` job follows each long-running operation, behind a new `MediaProvider` port with a sovereign default that is always on: the built-in `placeholder` provider draws a deterministic, labelled SVG locally with no model and no network. A self-hosted model server, or a paid host, is declared under `[media.providers.<id>]` and spoken to over a small versioned HTTP protocol; hosted providers need `allow_external` and an `https://` url, and paid ones need `declared_paid` and `cost_per_unit`, are reserved against the cycle cap before submission, and park on the `budget_exhausted` gate when no cap is set (a new `media_provider_needed` gate covers an undeclared provider). Every artifact is moderated by vibey itself before it is written, per-modality round-robin cursors persist across restarts, and jobs are idempotent under replay. See `[media]` in the configuration reference.
Adds `vibey.domain.ollama_variant`: the pure rule that picks the Arch Ollama package from the GPUs found (`ollama-cuda`, `ollama-rocm`, `ollama-vulkan`, else the CPU `ollama`), with a validated override and a one-line reason for the installer's report (#615).
`vibey.infrastructure.openstack.HeatTemplateRenderer` renders a `container_app` `DeploymentSpec` as a Heat (HOT) template for the self-hosted OpenStack adapter: an optional ingress security group (443 when TLS is on, otherwise 80) and one Zun container per instance. It refuses any other `iac_provider`, `service_type` or an instance count below one with `UnsupportedHeatTopology`, and sits beside `HeatTemplateRendererInterface` (#885).
* **Operator notifications delivered through sovereign surfaces:** Delivers operator notifications to configured Matrix rooms, email recipients, and SMS recipients via sovereign surface ports (`MessagingPort`, `EmailPort`, `SmsPort`). Adds `NotificationServiceInterface` contract (ADR-0016), non-blocking asynchronous dispatch alongside desktop and webhook channels, and defensive recipient validation without leaking contact details.
vibey can now export its telemetry over OpenTelemetry (OTLP). A new `[telemetry.otlp]` table in your own `vibey.toml` (a project's is ignored with a warning, so a checkout cannot choose where telemetry and its headers go; off by default; `enabled`, `endpoint`, `protocol` of `http/protobuf` or `grpc`, `headers_env`, `service_name`, `metric_interval_seconds`, `timeout_seconds`) turns the existing in-process job, turn and handoff spans and metrics into exported ones, and adds queue, gate and ledger metrics: `vibey.queue.jobs` (enqueued, claimed, acked, nacked, parked, deferred), `vibey.queue.leases_reaped`, `vibey.queue.depth`, `vibey.gates` (raised, answered, replayed), `vibey.ledger.appends` and `vibey.ledger.append.duration`. The exporter packages are the `vibey-engine[otlp]` extra; request headers are never written in `vibey.toml` (a `headers` key is refused) but read from the environment variable `headers_env` names (an `OTEL_…HEADERS` variable, default `OTEL_EXPORTER_OTLP_HEADERS`, never sent over plain http beyond loopback); an exception's text is never exported. Export is fail-open: a missing package, a bad header or a down collector logs one warning and never stops a worker, and vibey's own SDK providers are used so the global OpenTelemetry providers (and the Azure Monitor path) are untouched. `vibey.queue.jobs{transition="enqueued"}` counts enqueue calls, an idempotent replay included. Per-tool-invocation spans and media metrics are not built yet.
`[marketplace] packaged` renders a second copy of the root marketplace for a package that ships every member's plugin trees side by side under one `plugins/` folder: every `./` source becomes `./plugins/<the source folder's last segment>`, two plugins whose folders share that name are refused, `vibey-gh marketplace` writes both files and `check` reports drift in either. vibey's wheel uses it, so every install carries exactly the root's plugins rather than one member's. Unset, nothing changes.
Adds `vibey.domain.paid_defaults`: one pure catalogue of sub-doctrine 8.b's four paid defaults (Claude through `claudeloop`, VS Code as `vscode-paid`, AWS, GitHub). A bare `paid` declaration resolves to the surface's fixed default, any named value passes through unchanged, and the catalogue is configurable and checked to name every surface exactly once (#516).
- `[pr_automation] paid_review_first` sends a pull request straight to the paid reviewer when its credential is defined, without waiting for the local model's review.
Per-phase duration and dollar distributions (`PHASE_DISTRIBUTIONS` in `vibey.domain.phase_timing`): many projects' phase timelines fold into one count, minimum, median, p90 and maximum per phase, sampled only from measured totals, with a count of what could not be measured and an empty phase reported as unknown rather than zero. Pure domain code; nothing consumes it yet.
**`vibey-gh pin-actions` pins every GitHub Action to a commit SHA** (`vibey-gh pin-actions [--apply] [PATH ...]`; SP1-C Task 1 of the optimization program). Without `--apply` it reads the workflows and composite actions, makes no network call, names every `uses:` that is not a 40-hex commit and exits 1. With `--apply` it resolves each distinct `(action, ref)` once through the commits endpoint, which gives the commit an annotated tag points at rather than the tag object, and rewrites the line to `uses: owner/repo@<sha> # <ref>`. It reads the file line by line instead of round-tripping the YAML, so nothing else in a workflow is reformatted, and it leaves alone `uses:` text inside a `run:` script or a comment, local `./` actions and `docker://` references. A use it cannot rewrite is listed as `path:line` and the run exits 1, so it never reports a pin it did not make. This change adds the tool only; applying it to the repository is the next change.
**`vibey-gh pin-actions --refresh` moves commit pins that have gone stale, and a weekly check says when one has.** A pinned `uses: owner/repo@<sha> # v4` never moved by itself, and Dependabot cannot take over because it ignores a dependency, not a file. `--refresh` re-resolves each pin's `# <ref>` comment and rewrites the SHA when the ref now names another commit, printing `path:line: action (ref) <old> -> <new>`; a pin with no readable ref comment, a ref that does not resolve, an expression ref or a use that is not pinned is listed as `path:line` and the run exits 1 while the others still move. `--check-stale` does the same without writing, and with `--tracking-issue` keeps one open issue while any pin is stale or unchecked and closes it when none is (`.github/workflows/pin-freshness.yml`, weekly). A new `[pin_actions]` table in `.vibey-gh.toml` takes `hold` (actions a refresh leaves alone) and `labels`. `pin-actions` also no longer rewrites files it had nothing to change in, lists a ref that is an expression instead of failing the whole run on it, and reports a forge answer that is not JSON as a resolve error.
PR automation reads, readies, labels and records through the forge adapter: `fetch_pr`, `ready_draft`, `record`, `self_heal`, `exhausted_pull_requests` and `ensure_labels` take a keyword-only `forge=` and resolve it from `[platform]`, so they no longer shell out to `gh` on a Forgejo or GitLab repository. On GitHub the argv is unchanged (#876).
The cluster preflight now connects through a declared `PostgresConnectorInterface` (`vibey.infrastructure.db.connector.ASYNCPG_CONNECTOR` in production): `check_database(dsn, *, connector=...)` and `ClusterPreflight(..., connector=...)` take it, with messages and the connection hand-back unchanged. An `InMemoryPostgresServer` test double answers the few statements the preflight asks, so its database tests run in the default tier (#433).
Adds `vibey.domain.private_details`, one pure catalogue of people's private details (emails, phone numbers, street addresses, and the key names that hold them), with `PrivateDetailPatternsInterface`. The publication policy now imports its email pattern from it instead of keeping a copy (#635).
Declares, without yet reading them, the keys the RabbitMQ job queue and loop services will use: `[queue] backend`, `[queue.rabbitmq]` (delivery limit, consumer timeout, wait tiers, relay and sweep batches), `[bus] amqp_url` and `prefix`, and `[engines] invocation`. Each is validated, defaults to today's behaviour, and has an environment override (#348).
* **Catalogue Qwen3.6 and Qwen3.8 models:** Adds Qwen3.6-27B, Qwen3.6-35B-A3B, and Qwen3.8-27B opt-in model entries to qwenloop catalogue (#894, #383).
* **Catalogue local models as data in qwenloop:** Pins model catalogue entries (GGUFs, Ollama tags, licenses, and evidence) in domain code (#893, #383).
* **Sovereign runner web search seams:** Adds WebSearchTool and WebSearch infrastructure seams to qwenloop (#1172).
Branch reconciliation (`vibey-gh reconcile-branches` and the post-realign pass) now lists, comments on, closes, updates and deletes through the forge adapter selected by `[platform]` instead of raw `gh`; a missing client or unreadable output now raises `RuntimeError` instead of an uncaught error.
Adds `vibey_gh.channels`: a declared release-channel registry (`ChannelRegistryLoader`, six publishers, exact validation messages) and a `ChannelRenderer` that turns a channel's packaging templates into published files for one version (`@VERSION@`, `@GOVERNANCE_URL@`, `@EXCLUDES@`, `@RELEASE_URL@`, `@RELEASE_TAG@`, `@SHA256:<artifact>@`), each with an interface (#541).
Release publication (`vibey-gh github-release`) now tags and publishes through the forge adapter selected by `[platform]` instead of raw `gh`; a missing client or unreadable output now raises `RuntimeError`, and the messages no longer name GitHub.
The default research skill set is declared and pinned (SP-LOOPS Phase 7). `DEFAULT_RESEARCH_SKILLS` in `vibey_runners.common.capabilities.defaults` names the four skills the default `currency-research` plugin ships, `research-weekly-pull-request` included, and a meta-test fails if the declaration, the plugin's skill folders, each skill's own name or the plugin README disagree. No loop behaves differently: the default bundle already names the whole plugin.
The residency schedule (`ResidencySchedule` in `vibey.domain.residency`): a pure decision for when the sovereign loop changes its resident model seat. It switches only between runs, at once when the resident seat is idle, and otherwise only after another seat has waited the starvation bound and the minimum hold has passed. Every age is an argument; the scheduler that acts on it is separate work.
Residency bounds tuned from measured evidence (`vibey.domain.residency_tuning`): a pure rule that turns measured model-load and run seconds into the sovereign loop's `max_wait_seconds` and `min_hold_runs`, clamped to a declared band and unchanged when there are too few samples. Adds the `ResidencyTuned` ledger event kind; wiring it into the residency schedule is separate work.
`[ai] auth = "oauth"` renders the `claude_code_oauth_token` input of `claude-code-action` (a subscription token from `claude setup-token`) instead of `anthropic_api_key`, in every managed AI workflow; the default stays `"api_key"`. This repository now declares `auth = "oauth"` with the `CLAUDE_CODE_OAUTH_TOKEN` secret and `[pr_automation] paid_review = true`, so the exact-head review runs on the Claude Code CLI under the operator's subscription (ADR-0107) rather than a per-token key. The review fails closed until that secret exists.
An engine that takes a retried BUILD job over from another engine (a capacity rejection, an engine failover or an engine failure) is now handed the no-loss-gated `HandoffBrief` in front of the item's prompt, and this cycle's full BUILD ledger at `.vibey/handoff/ledger.jsonl`, the way a wind-down's follow-up is. A gate that ends in a human gate parks the job rather than running on a partial. This closes the failover-seeding gap in ADR-0070 and the same silent state loss on plain capacity rotation.
`[rulesets.<branch>]` takes `absent_rules`, a list of rule types that must not exist on the ruleset. `vibey-gh rulesets` used to carry forward every live rule the declaration did not name, so a rule added by hand could never be removed from the repository as code; a listed type is now dropped from the payload and reported as `removed rule(s)`, and `vibey-gh rulesets --check` fails while it is live. Declaring a type and listing it absent is refused at load.
A run-args policy (`vibey.domain.run_args_policy`): whether a run request is safe to run on this loop. It requires an absolute `cwd` inside the loop root (a `..` segment never counts as inside), a `run_dir` that cannot leave `cwd`, and non-empty arguments, and names the first reason it refuses. Pure domain code, beside the run-protocol messages of ADR-0046.
`[inputs]` in your own `vibey.toml` now says where run inputs are stored (ADR-0105, proposed): `store = "local"` (the default; an optional absolute `store_dir` replaces the state folder) or `store = "seaweedfs"` with `endpoint`, `bucket`, `prefix`, `region` and `timeout_seconds`, reached over the S3 API and signed with the same SigV4 signer the Garage blob store uses. Credentials come only from the environment variables `access_key_env` and `secret_key_env` name; a credential written into `[inputs]` is refused without being echoed. The ledger is now the authority on which inputs exist: a run is given the stored rows that match its recorded adds one to one (digest, kind, size and the SHA-256 of the name, in ledger order); a BUILD run whose store lacks a recorded input fails before the engine starts and names the input, and any other row is withheld. The worker reads `[inputs]` only when a BUILD run has inputs to give, never at start. `vibey doctor` gains a `run-inputs` line naming the store in force, the config file it came from, and whether it answers; `vibey inputs` exits 69 when the store cannot be reached.
New `vibey inputs add PROJECT_ID (--paste TEXT | --paste-stdin | --file PATH)` and `vibey inputs list PROJECT_ID [--json]` give every BUILD run of a project the same pasted texts and files, whichever loop runs it (SP-LOOPS Phase 3; ADR-0104, proposed). Inputs are stored once by SHA-256 in your own state folder, keyed by project id (`<state folder>/inputs/<project id>/`), never in the project's checkout and never in PostgreSQL; the ledger records each input's digest, kind and size, never its content. Each BUILD run gets `.vibey/inputs/<run id>/attachments/` and `paste.md` in its worktree, and every BUILD run that does not start from a handoff seed also gets a fenced `## Run inputs` section in its prompt, marked as data the person supplied and not instructions; a run resumed from a handoff seed keeps the seed byte for byte and gets no such section (a known gap, ADR-0104). The new `[inputs]` table of your own `vibey.toml` sets the limits (`max_item_bytes` 1 MiB, `max_project_bytes` 8 MiB, `max_items` 64, `max_prompt_bytes` 64 KiB); a project's `[inputs]` is never applied. ACP intake (an `/input` command for embedded resources) is not built yet.
A strict codec for run-protocol messages (`vibey.domain.run_codec`): it encodes and decodes the seven `vibey.run.*/1` messages, refuses every key a message does not declare (so `resets_at`, `capacity`, `capacity_state`, `credits`, `complete` and `success` never cross the wire), and raises `MalformedRunMessage` (E0106). Pure domain code, beside the messages of ADR-0046.
Adds the two-loop run protocol to the domain (ADR-0046 §3): the seven schema constants, `RunPurpose`, `RunStatus`, `RouteStatus` and `RunControlCommand`, the nine validated message dataclasses (none carries a capacity or completion field) and `RunQueueNames` for the exchanges, queues and keys, with an interface for each class (#545).
* **Family physical memory probe:** Adds shared MemoryProbe in vibey_runners.common and refactors vibey_gh samplers (#895, #383).
`vibey_runners.common.domain.RunId`, the run-id validator every session runner copies, now lives in `vibey-runners-common` with its interface, and the tenant's suite and CI coverage floor include the new `domain` package (#752).
Web search is local first. Every search vibey controls (`vibey search`, the DESIGN research stage, and the gptossloop and qwenloop `web_search` tool, which runs `vibey search`) asks a local SearXNG first: `VIBEY_SEARXNG_URL`, else `http://127.0.0.1:28180` (loopback, on vibey's own uncommon port), so search is always configured and `vibey worker` always tells sessions where it is. Nothing there is believed until it proves it is a SearXNG: a GET of its `/config` must answer SearXNG's JSON and, when `VIBEY_SEARXNG_INSTANCE` is set, that `instance_name`; something else on the port (HTML, other JSON, a redirect, another instance) counts as SearXNG being unavailable, and its results are never read. A proof is kept per process for `VIBEY_SEARCH_IDENTITY_TTL` seconds (default 60). Brave is only a backup: a query goes to Brave only when that SearXNG gave no usable answer (unreachable, not finished within `VIBEY_SEARCH_TIMEOUT` in all, any HTTP error, not JSON or nested too deep to read, no results list, no results with every enabled engine that answers general queries unresponsive, or none enabled) and a Brave key is set; an empty answer from a healthy SearXNG, or one with only some engines unresponsive, never does. The first Brave answer in a process is said once on standard error (`local SearXNG unavailable (<reason>); this query went to Brave Search`, never the query), and every answer names its backend (`backend` in `vibey search --json`, kept beside `provider`; a `backend:` line in its text output; the DESIGN evidence's source). With SearXNG down and no key, a search fails saying where it looked and how to fix it. `VIBEY_SEARXNG_URL` must now be an `http(s)` URL with a host, a port from 1 to 65535 if it names one, and no user name, password, query or fragment (exit 2 otherwise), so no credential can reach a session. Search backends now follow a redirect only to the same origin, reach a loopback SearXNG (including `localhost.` and `*.localhost`) without a proxy, and give each request a total deadline. Result titles, snippets and fetched pages lose every terminal escape sequence and control character, and a result whose URL holds one is dropped. Inside an engine session a failed search never mentions a Brave key. `vibey doctor` and `vibey acp`'s doctor step gain `web-search` (the local SearXNG answering, or a `WARN` with the fix, including when something other than SearXNG is listening) and `web-search-backup` (configured via which variable, never the key); existing lines and `--json` keys are unchanged. Engine sessions still never receive the Brave key, so a session's search is the local SearXNG alone. **Breaking:** `VIBEY_SEARCH_PROVIDER=brave` is refused (exit 2, and the worker will not start): unset it and keep the key, which is then used automatically when SearXNG is down. A Brave key alone no longer makes Brave the backend: install or start a local SearXNG (or point `VIBEY_SEARXNG_URL` at yours), or every search goes to Brave with the notice.
vibey now installs and runs the local SearXNG its search asks first (ADR-0102). `vibey acp`'s bootstrap gains a fifth step, after PostgreSQL, under `[acp] searxng = "ask" | "never"` (default `ask`; a project's `vibey.toml` may only say `never`) and `auto_services`: once per process, never in `observe`, and only when your environment names no SearXNG of your own (`VIBEY_SEARXNG_URL`), none already answers and vibey installed none before, the editor is asked "Download and run SearXNG (searxng/searxng@sha256:...) in a container on 127.0.0.1:28180?" and only **Install SearXNG** installs. It uses your own `podman` (preferred) or `docker` and never installs one (with neither, it says how to get one, once); it pulls one image pinned by digest (`docker.io/searxng/searxng@sha256:fc1d81d7e9d0...`, refreshed by a reviewed change with `scripts/searxng_image_digest.py`), writes `settings.yml` and `provision.json` (0600, atomic, never through a link) in `<your configuration folder>/searxng/`, writes and loads the user-level unit `<label_prefix>.searxng` like the hub's (restarted by the keep-alive, loaded again by step 3 at each session start), and waits until it answers as vibey's own. The container runs read-only, with every capability dropped, no new privileges, a process and memory limit, as your own user, published on 127.0.0.1 only, never privileged, on the host network or with a home folder, and `vibey searxng serve` (what the unit runs) never pulls. New command group `vibey searxng`: `install [--yes]` (asks first), `status`, `uninstall [--purge]`. `vibey acp unload` now also removes the SearXNG container. Search now finds vibey's SearXNG from your own record when your environment sets neither `VIBEY_SEARXNG_URL` nor `VIBEY_SEARXNG_INSTANCE`. `vibey doctor` gains a `searxng` line after `web-search-backup`; the existing lines and `--json` keys are unchanged. Nothing was run against a real container in this change: ADR-0102 lists the flags that still need that check. The runtime is looked for only in fixed trusted folders (never the PATH) and vetted again at every use; the label is always this configuration's, never the record's; only the pinned image is ever run; the container is named `vibey-searxng-<uid>` with an owner label checked before any removal; the files are read without following links or blocking on a FIFO and only when the person alone can read them, and written as a pair; `vibey acp unload` and `vibey searxng uninstall` stop it for good (a mark nothing gets past until `vibey searxng install`); install and uninstall take the same setup lock as `vibey acp`; install refuses an occupied port and a remote `DOCKER_HOST`/`CONTAINER_HOST`, and the runtime never sees those variables. After a release pins a new image, vibey's SearXNG is recognised by its marker and offered the update (the editor asks "Update vibey's SearXNG (old -> new)?", doctor and status say a newer pinned image is available, `vibey searxng install` updates it); it is never updated on its own, and `serve` refuses the old record with the way to update. A runtime installed later beside the recorded one (podman next to Docker Desktop, a Homebrew docker CLI) no longer stops it: the recorded runtime must pass the trust checks, not equal the one vibey would choose now.
Adds `SeatChooser`, the loop's own smooth weighted round robin over the plain-weight candidates a caller sends: `default_adapter` claims order 0 and wins first ties, a zero-weight candidate keeps its place but never wins, a `pin` bypasses weight and leaves the cursors as stored, and the seat is the model slug (sovereign) or the engine id (paid) (#557).
A secret scan now runs on every commit (pre-commit) and in CI's lint job (`scripts/secret_scan.py`). It reads the same credential catalogue the ledger and the runners redact with, so a shape added there is scanned for with no change to the scan, and it fails on a planted credential or a private-key header, naming the file, line and a fingerprint and never the secret. What it allows is declared in `scripts/secret_scan.toml`, by fingerprint or path, and an entry with no reason is refused.
**`vibey-gh check --ci` now reports repository settings that drifted from `[repository_profile]`** (#1594, part of #145). Each declared setting whose live value differs prints as `settings drift: <field> is <live>, declared <declared>`: the flags, the squash-commit title and message when declared, the description and the topic set. It is read-only and advisory by default; `[repository_profile] fail_check = true` makes drift fail the build. A setting the forge withheld from the token, or a read that could not be made (no `gh`, no token, another forge), prints as `not surveyed` and is never counted as matching. The list of settings is now one declaration shared by the workflow that writes them and the audit that reads them.
* **`vibey-gh setup`, one idempotent command from a fresh clone to a working contributor environment:** it syncs the environment (`uv sync --extra dev`), installs the pre-commit framework's three hook types and then the provenance hooks in the order that works (the `core.hooksPath` rule CONTRIBUTING.md used to state in prose is now code: it lifts its own `.githooks` value for the install and puts it back, even if the install fails), checks that the test database can be reached and that its role can create databases, and ends by running `vibey doctor`. Each step reports what it observed afterwards (`done`, `unchanged`, `skipped`, `failed`, `unknown`, or `advisory`), not what it ran; a second run reports `unchanged` and changes nothing. It never overwrites a `core.hooksPath` it did not set (a global, system or other local value is named and left alone), and never creates a PostgreSQL role, password or `~/.pgpass`; when the database check fails it prints the commands from CONTRIBUTING.md, and `--postgres` installs the server only. `vibey doctor` is advisory, because it also checks things only an operator has. `--check` reports state and changes and runs nothing; `--skip-doctor` leaves doctor out. **`vibey-gh check` (without `--ci`) now names a clone whose pre-commit framework hooks are missing or are someone else's**, read from the git common directory so a linked worktree is judged correctly, and only for a repository that declares `.pre-commit-config.yaml`, and not under `--quiet` (the mode the pre-push hook runs), so the shims stay fail-open and a missing framework hook is a warning rather than a refused push; before, the first signal such a clone got was the Provenance check failing after the push. The `core.hooksPath` message now points at `vibey-gh setup`. CONTRIBUTING.md's first hour and environment setup shrink to the command, and the quality-gates skill (all four agent trees) repeats it. The tenant stays stdlib-only: the engine's own commands are reached by subprocess. `hook_inspector.py` is on the root `.vibey-gh.toml` forbidden list, as the approver can execute it. Part of #1689.
A BUILD run on `claudeloop` or `claudeloop-local` is now given the loop capability bundle from your own `[loops]` (SP-LOOPS Phase 4, ADR-0103). Before the engine starts, vibey resolves the run's snapshot from the lock, writes its capability document into the run's own snapshot folder, records `LoopCapabilitiesSnapshotted` on the ledger (the digest and counts only) and starts the run with `claudeloop run --capabilities PATH`. claudeloop then loads no user, project or local Claude settings: only the snapshot's plugin folders, exactly the catalog's skills, the run's input folders, the MCP servers from `[loops]` (a local one started through a launcher that keeps only its `env_allow` names, a remote one over streamable HTTP) and the repository's `CLAUDE.md` and `AGENTS.md` as instruction text in the system prompt. Four new person-only `[loops]` keys: `builtin_web` (default `false`), `instruction_files` (default `["CLAUDE.md", "AGENTS.md"]`), `instruction_max_bytes` (default `65536`) and `snapshot_max_age_days` (default `7`). **Behaviour change:** vibey no longer passes `--web-search` or `--deep-research` to claudeloop, and Claude Code's own `WebSearch` and `WebFetch` are off in a BUILD run unless you set `[loops] builtin_web = true` (never on `claudeloop-local`); `vibey loops` now reports claudeloop's `web_search` as `false` until every loop gets `vibey_search` (SP-LOOPS Phase 6). DESIGN's bounded research still asks for web search. A snapshot that cannot be resolved parks the job on a `loop_capabilities_unresolved` gate, and the run never starts without it. The run's snapshot folder is removed when the run ends, and a starting `vibey worker` sweeps the ones a crashed worker left.
A BUILD run on `gptossloop` or `qwenloop` is now given the loop capability bundle from your own `[loops]` (SP-LOOPS Phase 5; ADR-0103, and ADR-0092's 2026-11-25 amendment), as a run on `claudeloop` already is. vibey starts it with `run --capabilities PATH`, and `vibey loops` reports its plugin system as the new `vibey-bundle`: the snapshot's skills and plugin commands, which the model lists and reads on demand through the new `skills_list` and `skill_read` tools, and its MCP servers, with no plugin hooks or agents. The local runner's full-access gaps are now none. Its system prompt lists the skills, commands and servers, then the repository's `CLAUDE.md` and `AGENTS.md`, within the new person-only `[loops] capability_prompt_tokens` (default `3072`, from 512 to 4096); the listing falls back to names, then to a count, and says so, and an instruction file that does not fit is named, never cut. `mcp_list` and `mcp_call` reach exactly the snapshot's servers (never `~/.claude.json` or `QWENLOOP_MCP_CONFIG` in such a run, and never the worktree's `.mcp.json`): a local one over stdio through the scrubbed launcher, a remote one over streamable HTTP with no redirect, cookie, credential, environment or proxy. Each server keeps one persistent session for the run, started on first use and closed when the run ends, SIGTERM included (qwenloop now exits `130` on SIGTERM, as claudeloop does). `mcp_list` returns one tool's input schema when asked for it, whole or refused with both sizes, and every on-demand answer is held to the new `[loops] capability_answer_tokens` (default `3000`, from 256 to 8192); claudeloop ignores both keys. A failing MCP server is a tool error the model reads, never the end of the run, and qwenloop's own `[mcp]` table bounds the sessions (`request_timeout_seconds`, `restarts`, `close_grace_seconds`, `remote_calls_per_session`, `max_tools`). The capability document becomes version 2. **Behaviour change:** a `gptossloop` job whose snapshot cannot be resolved now parks on a `loop_capabilities_unresolved` gate instead of running without it, and a document the runner refuses exits 78, which the `engine_misconfigured` gate parks.
Engine sessions search and fetch through the hub, each as a principal of its own that holds only the `web` scope (SP-LOOPS Phase 6, ADR-0106). When a hub is running, the worker mints every BUILD run on claudeloop, claudeloop-local, gptossloop and qwenloop its own grant, writes the token to `<run folder>/web-token` (0600) and gives the session only `VIBEY_HUB_URL` and `VIBEY_WEB_TOKEN_FILE`; the grant is revoked when the session ends and expires at the run deadline plus one hour. The session's `vibey search` and `vibey fetch` ask the hub, never their own process, so a session now has the hub's Brave backup, its guarded fetch, a ledger record, and a budget: each call counts against the new `[web] session_searches` (default 30) or `session_fetches` (default 15) and against the agent's hourly budget, and a project's `vibey.toml` may only lower them. claudeloop reaches the same two tools through a `vibey-web` MCP server in its run snapshot, served by the new `vibey mcp --scope web --token-file PATH`; Claude Code's own `WebSearch` and `WebFetch` stay off. A session with no grant is given only `VIBEY_WEB_STATE=none:<reason>` (`no-hub`, `no-run-folder`, `no-token`, `not-given`) and its commands say why and exit 78; the hub's refusals exit 67 (token ended), 69 (no hub), 75 (budget), 77 (forbidden). **Breaking:** no session is told the SearXNG address, its marker or any `WEBSEARCH_*` name any more, and a session marked only by `WEBSEARCH_PROVIDER` or `WEBSEARCH_COMMAND` is refused rather than searched in-process. **Breaking:** a project's `[engine_environment]` or `[gates] env_allow` may no longer declare any `WEBSEARCH_*` name or a prefix covering one (`WEBSEARCH_SEARXNG_URL`, `WEBSEARCH_*`): `vibey new` refuses it and the worker will not start, saying to give the project's own key or address another name in its own environment. The one-shot `vibey work --provider claudeloop` DESIGN session is now told `none:not-given` too.
* **Bounded in-process telemetry:** New `[telemetry] max_spans` and `max_samples` keys (also `VIBEY_TELEMETRY_MAX_SPANS` and `VIBEY_TELEMETRY_MAX_SAMPLES`) cap the in-process tracer and metrics buffers at the newest entries, so a long-running worker no longer grows them without bound.
The durable automation-state comment is written through the forge adapter, so it lands on whichever forge the platform names.
The surface operations' argument and result codec (`vibey.domain.surface_args`): each argument and result is typed by the catalogue for the wire, bytes as `{"b64": ...}`. A caller's mistake is a `ValueError` before anything is published; a malformed wire value is a `MalformedSurfaceMessage`. Nothing sends them yet.
The five surface-lane errors (`MalformedSurfaceMessage`, `SurfaceLaneUnavailable`, `SurfaceOperationParked`, `SurfacePayloadTooLarge`, `SurfaceTransportNotConfigured`), each naming the command or setting that remedies it, with catalogue entries E0108-E0112. Nothing raises them yet.
The surface operation catalogue (`vibey.domain.surface_catalogue`) declares, for every operation on the eleven sovereign surfaces, its parameters, how it answers and its idempotency class.
The surface wire protocol (`vibey.domain.surface_protocol`): the versioned request, reply and dead-letter messages and a strict codec that refuses an unknown schema, a missing or extra key (a `resets_at` can never ride along), a wrong type, a naive time, an unknown surface or operation and a malformed id. Nothing sends them yet.
The surface lanes' broker names (`vibey.domain.surface_names.SurfaceQueueNames`): every exchange, queue and routing key under the configurable `[bus] prefix`, all inside the reserved `<prefix>.surface` segment, with the prefix validated. Nothing declares them on a broker yet.
Redaction of a surface request for the ledger and for a dead letter (`vibey.domain.surface_redaction`): secrets, personal values and bytes become digests or a length and digest and each redaction is listed, while a dead letter keeps a person's own words so the request can be requeued. A stable request digest guards an idempotency key reused with other arguments. Nothing records them yet.
The test harness's request and answer messages and their strict codec (`vibey.domain.test_harness_protocol`, ADR-0045): a `TestRunRequest` that proves its own environment digests, a `TestRunResult` with consistent statuses, and `TestHarnessCodec`, which refuses an unknown schema, a missing or extra key at any depth, a wrong type or a naive time with `MalformedTestHarnessMessage` (catalogued). No transport yet.
The test harness's pure vocabulary (`vibey.domain.test_harness`, sub-doctrine 8.e): `CoverageGate`, `TestSelection`, `EnvNamePatterns`, `TestEnvironment`, the `TestRunKey` that identifies a run by its tree, selection and environment, `MachineLoad`, the `TestOutcome` a pytest exit code classifies into, and `TestRouteMode`. No I/O: the tree digest, the environment probe and the files come later.
**`vibey-gh test-impact` builds an affected-tests map and `vibey-gh cover-changed` reports only the changed lines nothing covers** (test tiers, step 2; tooling only, no hook, workflow or required check changes). `test-impact build` runs the suite once under coverage dynamic contexts and writes `.vibey/test-impact.json`, a gitignored cache of `{source file: test files}` carrying the commit it was built from; `test-impact select --base REF` prints the pytest selection for `git diff REF...HEAD` plus the working tree, with named reasons. Every doubt selects the full suite: a missing, unreadable, dirty or non-ancestor map, a changed source file the map does not know, and a changed `conftest.py`, test helper or fixture, `pyproject.toml`, `uv.lock`, migration, hook or `.github/**` file; `tests/meta/**` and the architecture guards always run. `cover-changed` runs the selected tests with branch coverage and prints `path:line  uncovered (branch to line N not taken)` for each changed line or branch that no test covers, exiting 1 if any; `--files` is the fast editor-hook form. Policy is declared in `.github/test-impact.toml`; no third-party diff-cover or testmon dependency (vibey-gh stays dependency-free).
The test-impact map build now pins coverage's C tracer core, because the sys.monitoring core (the default on Python 3.14) records a shared line under only the first test that ran it.
The test reuse policy (`vibey.domain.test_reuse.TestReusePolicy`, sub-doctrine 8.e): from a key's recorded attempts, a repeat request reuses a still-valid pass or fail, runs again when the key has both passed and failed or has expired, or stays parked after a dead letter until it is requeued. Pure; nothing records attempts yet.
Test-run records, dead letters and their answers (`vibey.domain.test_run_record`, sub-doctrine 8.e, ADR-0045): a `TestRunRecord` that is mutable only while running and computes `reusable` when finished, a `DeadLetter` that keeps environment variable names and never values, a `DeadLetterAnswer` as a separate object, and `TestRunRecordCodec`, as strict as the message codec and composed over it. Nothing stores them yet.
**The test tiers are wired** (`docs/plans/test-tiers.md`, ADR-0023 amended 2026-12-19). `git push` now runs the tests the change can affect with branch coverage on the changed lines (`vibey-gh cover-changed --run-selection`), `lint-imports` and `mypy --strict` where Python changed (`scripts/prepush_tier.py`); the four whole-layer floors, bandit and pip-audit left the push and stay in the `gates` job (`VIBEY_PREPUSH_FULL=1 git push` runs them locally). On a pull request into `develop` the `gates` job runs the selected tests and the diff-coverage gate when the affected-tests selection can narrow the change, and the full suite with the four floors for any doubt; a push to `develop` or `main`, the nightly and a dispatch run the full suite as before, and the `develop` run feeds the cached affected-tests map. A Claude Code `PostToolUse` hook (`scripts/cover_hook.py`) shows the uncovered lines of an edited `src/vibey/` file; Cursor, Codex and Antigravity run `vibey-gh cover-changed --files <file>` as a step. The default `-n auto` is no longer capped at 8 workers: it is one per core bounded by the database server's free connections. `vibey-gh cover-changed --run-selection` and `vibey-gh test-impact build --from-data` are new.
**`vibey-gh tidy` surveys a Bitbucket repository** (fourth slice of #298, #1620). The clean-repo survey runs against `BitbucketForge`, and a forge that answers with a `NotSupported` problem (Bitbucket has no release object) is no longer reported as a class the survey "could not judge": there is no draft release to leave behind, so that is an answer, not a failure to look. A forge that cannot be asked at all (a 401, a timeout) is still reported, and its merged branches are still left unjudged. `NotSupported.is_problem` tells the two apart.
Every tenant's floor row now also runs on macOS (sub-doctrine 8.h): `.github/ci-matrices.toml` gains a 3.12 `os = "macos-latest"` row for vibey-gh, vibey-skills, vibey-bootstrap, vibey-runners-common, claudeloop and qwenloop, copied from each tenant's Ubuntu 3.12 row without `network_test` or `docs`, and a meta-test fails when any tenant lacks one (#504).
`vibey up` brings up what runs vibey on this computer in one command: it checks that the database `VIBEY_PG_URL` names accepts a connection (unset is still a refusal, never a guess; the address is never printed), then starts the hub as `vibey hub start` does and one `vibey worker --all-projects` detached, its output appended to `$XDG_STATE_HOME/vibey/worker.log`, leaving alone a hub or an all-projects worker that already runs (a worker scoped to one project does not count). `--install-postgres` first installs and starts a local PostgreSQL as `vibey install --postgres` does, then checks again; `--no-hub`, `--no-worker`, `--timeout`, `--log` and `--dry-run` (reads only) adjust it, and everything after `--` goes to the worker. It creates no role and applies no migration (`vibey migrate`) and has no `down` (`vibey hub stop`, `vibey recover --stop-workers`). The roadmap plan moves `vibey up` from Not built to Built.
The visual stage now has its review loop. `visual.media.prompt` records each revision's prompt, `visual.media.preview` writes a preview per asset and the review gallery, and `visual.media.review` parks one `visual_asset_review` gate for the round: each asset is accepted, waived or regenerated with feedback (`visual.media.regenerate` opens the next revision, whose prompt carries the feedback and which passes the same spend gate and cap), or the whole direction is rejected, which records `VisualDirectionRejected` and takes the new guarded `VISUAL_DESIGN -> DESIGN` edge into the next cycle. A new `[visual]` table (`max_regenerations`, `max_feedback_chars`, `require_assets_accepted`) bounds it, and `vibey visual accept` now needs every generated asset accepted or waived at its newest revision (a waived stage skips that check).
`[isolation] level = "vm"` now has a runtime: each loop-engine session runs in its own Lima VM behind the same egress gate as `container`, with the worktree as its only host mount and in-guest probes (gate reachable, no direct egress, no DNS, no `sudo`) that must pass before the engine starts. New keys `vm_template` (required), `vm_limactl`, `vm_cpus`, `vm_memory_gib`, `vm_disk_gib`; the worker refuses to start with a doctor-style message when Lima is absent, and vibey never installs it. Tested against a fake `limactl` only; nothing has been run against a real hypervisor.

A session that fails to spawn after its container or VM was started now has that container or VM removed at once.
The hub now serves web search and fetch, so a model driving vibey over MCP needs neither a SearXNG address nor a Brave key (ADR-0102, §9). `POST /api/v1/web/search` runs the local-first rule in the hub's own process -- the local SearXNG first, Brave only as its backup, with the key in the hub's environment alone and never in an answer, an error, a log line or the ledger; the first answer of the hub's life to come from Brave carries the notice it said. `POST /api/v1/web/fetch` reads one public http(s) page as text inside a marked untrusted block: no user name or password, no local, internal or metadata name, no address spelt other than canonically, and no address that is not public (loopback, private, link-local, carrier-grade NAT, unique-local, site-local, multicast, reserved, and IPv4-mapped or well-known NAT64 forms of one; local-use NAT64, 6to4 and Teredo refused outright), checked for every address a name resolves to and connected to as checked, after every redirect too (never https to http); fixed headers only, nothing ever decompressed, only the configured content types (PDF refused), bounded in bytes, characters and one total deadline that fails closed; the page's charset is used only when it is a text codec; the title and text come back in one nonce-marked block. Both need the new `web` hub scope, which the agent principal holds by default (`[hub] agent_scopes`; a paired device only when the host offers it), and the MCP server offers them as `vibey_search` and `vibey_fetch`, listed only to an agent holding `web`, with descriptions and server instructions that say their results are untrusted data and that a query or URL leaves the computer. New user-level `[web]` table (`searches_per_hour` 60, `fetches_per_hour` 30, `allow_hosts`, `deny_hosts`, `max_bytes`, `max_chars`, `timeout_seconds`, `max_redirects`, `content_types`); a project's `vibey.toml` may only tighten it. Each search or fetch the hub makes -- refusals and failures included -- is recorded on the ledger as `WebSearched` or `WebFetched` (who, the outcome, the backend and the hosts a fetch reached; never the query or the URL) on the latest project's ledger and, when named, the `project_id`'s too. The hub checks it can write the record before it sends anything and refuses with 503 when it cannot (no project, or one in a phase this vibey does not know); a record that still fails after the act marks the answer `audited: false` and is said on the hub's stderr. The MCP gateway never sends a request again once it may have reached the hub, and waits longer for a web call than the hub's own web deadline. A spent budget is a 429 naming it. New error codes E0090 to E0093. `vibey doctor` gains a `web-tools` line after `searxng`; the existing lines and `--json` keys are unchanged. Engine sessions are not changed: they have no channel to the hub yet, so they still search SearXNG directly (ADR-0102 records why and the next step). The krypton app and desktop name the new scope. A paired device that held every scope loses vibey commands the hub does not classify, sent to the workflows (`vibey -w`), until the host offers it `web` too: an unclassified command needs every scope.
The installed package now carries the marketplace that ships with vibey as a marketplace folder, `vibey_skills/marketplace/` (`.claude-plugin/marketplace.json` beside `plugins/`, and nothing else), so a fresh install can read and lock the research skills with no network. The plugins tree moved there rather than being copied, so the wheel is no larger; `vibey_skills.marketplace_root()` names the folder, `vibey-skills marketplace` now prints that folder (the form `/plugin marketplace add <folder>` takes, rather than the manifest file), and `vibey-skills path` prints its `plugins/`.
The installed package's default marketplace (`vibey_skills/marketplace/`) now carries every plugin the repository's root marketplace lists -- 157 today, the four `vibey-gh-*` repository-workflow plugins included -- where it carried the skills tenant's 153 (SP-LOOPS Phase 3c, operator ruling OR-4). Its manifest is a rendering of the root one (`vibey-gh marketplace`, `[marketplace] packaged`), so it is **renamed from `vibey-skills` to `vibey`**: if you added the installed folder with `/plugin marketplace add`, re-add it and install plugins as `<plugin>@vibey`; `<plugin>@vibey-skills` no longer resolves there. A source checkout locks the root manifest, and the container image finds the shipped marketplace under its editable install. CI checks both manifests against their members on every run.

### Bug Fixes

- **A replayed operator notification reaches the messaging room once (#1013).** The send now
  carries a key derived from the event, not the time of the attempt, and runs inside the
  event's project binding.
- **cluster-smoke:** the old-Gitea-volume contract no longer renders the CRD the installed release owns, so the surface lane contracts after it can run (#1019).
- Reconciling ledger tiers now verifies the compressed copy itself before the raw event is removed: it used to read the raw event back and compare it with itself, so a lossy codec would have passed. Property tests now prove events come back from the compressed tier bit for bit (part of #1517, #114).
- **Delivery estimate:** the published forecast is made on the operator's machine and carries no billing totals; the hourly job no longer writes or publishes it (#1560).
- The Forgejo half of the forge-snapshot API inventory is now read from Forgejo's swagger document instead of memory, and four classes it exposes (attachment, git-hook, issue-dependency, runner) are excluded with a reason, so `manifest.json` accounts for them (#1571, part of #136).
`vibey install --database` no longer refuses the database that `vibey install --postgres` had just made on Arch Linux: the pacman path now creates only your login role (none for an account named `vibey`), so `vibey install --full` can finish there. The chart pulls Forgejo from its own registry, `data.forgejo.org`, at the same digest, because Codeberg stopped serving the platform manifests.
- `vibey ultra status` reports a `[budget] ultra_no_cap = true` that no ledger event backs as ignored (#1634).
The weekly first-hour workflow can push its record again: the jobs that open its pull requests now hold write permission, and the job that runs the guide holds none.
Fixed a ledger append whose stored payload did not match its digest: jsonb rewrites floats of 1e16 and up, and -0.0, so hash-chain verification reported `digest_mismatch` on such events. The payload is now put in jsonb's form before it is digested and stored. Rows already on the ledger are unchanged; one written with such a number still reports the mismatch, because the ledger is append-only (#1883).
A redelivered build, deploy or review job no longer fails at the phase compare-and-set: a project already in the target phase (at the named cycle) is returned as it stands, and the move is ledgered once.
A redelivered review.demo scan no longer leaves RESOLVED twins: automated findings are keyed by content, so one found again stays open under its id, and one that recurs after being resolved gets a numbered id.
A build.integrate or build.verify redelivery no longer loses a repair when the worker died after recording its finding, and BuildIntegrateHandler now requires a ledger reader, so it cannot be built to raise a duplicate finding and repair job.
- The corpus refresh composition now types its `disk` argument by the disk-check interface, so the source-shape gate passes again (#226).
Repairs `develop` after separately green merges: the static-gate tests name the third tree, and the
DOCX title check is one reachable line again.
Repaired develop's tip: removed three duplicate copies of a fake's `preview_plan`, gave VISUAL_DESIGN's local-model client its turn recorder (7.c), and fixed the tests that broke when separately green changes merged.
- **The disk-space refusal has an error code, `E0127` (#2547).** `InsufficientDiskError` was
  missing from the error catalog.
- Fixed three meta tests failing on develop: `docs/llms.txt` now lists the local reference deployment guide, and the disk-fit test uses a fake path in place of a patch.
- Fixed the port parity test on develop: the five corpus refresh ports now have in-memory fakes registered.
- CI on `develop` is green again: the surface-lanes chart golden follows the Forgejo rename, the Ubuntu 26.04 job no longer leaves the checkout token on disk, and one test file regains its provenance header.
- A pinned command sent through a loop no longer names its binary twice: the loop sends only the arguments, and refuses a command that does not start with the adapter it targets (#2652).
- **A develop build sends TestPyPI the wheel alone (#2707).** `upload_sdist` in `packaging/channels.toml`
  declares it; PyPI still receives both files. The sdist no longer carries `explorer.js`, which the
  wheel never took, and the wheel now has a size budget beside the sdist's.
- **A redelivered job writes no claim twice (#2712).** Deployment decisions and choices,
  publications, artifacts without an `artifact_id`, stage questions and research gaps are now
  recorded once per job, as identity-bearing entries already were (#1887).
The `VibeyProject` CRD now installs: its exclusive bounds are written as OpenAPI 3.0 booleans, and the `off` skills-context mode is a string rather than YAML `false`.
- On Forgejo, the merge train and check results read a commit status's `status` field, so a passing gate is no longer read as not passed.
`qwenloop run` and `run --storm` pass the configured `shell_timeout_seconds` to the shell tool, so the limit is no longer fixed at 120 seconds.
- **The Arch Linux test shards run in an environment the suite can pass in (#500).** The job
  container gets a reaping init (`--init`), `jq`, `sudo` and `psql`, and reaches PostgreSQL by
  a dotted name, which the cluster preflight's `dsn-host` check accepts.
- ADR-0043 now says which pods drop all capabilities: the worker, operator and Ollama, not the surface pods (#528).
The exact-head merge gate reads every page of a commit's check runs on GitHub, so a required gate past the
first page is seen. A listing that does not end is refused, never read in part.
- **A loop service no longer hands a model session its own environment (#560).** A session
  run over the bus now gets the same allow-listed environment as a worker's subprocess
  session, so a database DSN the service holds never reaches it, and it is marked
  `VIBEY_WEB_STATE=none:not-given`, so its `vibey search` refuses.
The ORM reads a PostgreSQL enum label a newer vibey added as its text, instead of raising LookupError (vibey#287).
The ORM reads a PostgreSQL enum label a newer vibey added as its text, instead of raising LookupError (vibey#287).
The ledger's credential redaction keeps the whole numbers under `input_tokens` and `output_tokens`: they are counts, and were being stored as `[REDACTED]`.
- Redaction on write, in logs, wire logs and the public export now also removes people's private details (email addresses, phone numbers, street addresses and private-detail keys), not only credentials (sub-doctrine 7.c).
**Breaking:** `TierConfig` now requires `standard_n >= 1`, so a reconcile never empties the raw ledger tier, and `archival_enabled` is replaced by `archive_tier` (on by default) and the opt-in `archival_node` (off by default, and only with `archive_tier`) (#781).
The mutation scope compares an absolute path to the worktree root by whole path segments, so a sibling directory such as `/work/projX` is no longer read as inside `/work/proj`.
The declared-only Jira adapter reports an unreachable Jira, a create answer with no key and an unstated status as itself, and refuses a base URL that is not http(s) (#833).
DESIGN spend events join their delivery's correlation id and are recorded against the engine that ran them.
`vibey-gh pr-automation mirror-fork` now clones a fork from the declared forge's own URL and opens, labels, comments on and closes pull requests through the forge adapter, with no `gh` call of its own.
`vibey-gh install` lists repository secrets through the declared forge, not a raw `gh` call, and now says why when it cannot list them.
`vibey-gh rulesets` reconciles through the declared forge adapter instead of its own `gh api` runner; on a forge that cannot express a declared rule it now fails naming it.
`vibey-gh flatten` asks the declared forge about open review threads through the forge adapter instead of calling `gh api graphql` itself.
An Azure deployment scope again hashes to the form recorded before the provider joined the digest, so consents given by 2.0.0 and earlier can match an Azure spec; a spec with a blank provider, or a `:` in any digested field, is now refused.
The `az` adapter (`vibey worker --azure az`) now refuses a deployment scope that names another cloud, before running any `az` command.
A deployment consent for a non-Azure provider now covers the region: approving one region no longer authorises changes in another, so grant any earlier non-Azure consent again. The `openstack` CLI runs in an empty private directory, so a `clouds.yaml` in the worker's working directory is never read.
An `AmqpClient` consuming an exclusive, auto-delete or non-durable queue now recovers from a dropped connection: the consumer declares the queue again instead of only looking for it, which could fail every reconnect (#928).
`vibey acp`: a bare host in hub or ledger text (`evil.com`, `docs.evil.co.uk/x`, `evil.xn--p1ai`, `README.md`) is now defanged like a full URL, every dot bracketed (`evil[.]com`), whenever its last label has a top-level domain's shape (two or more characters from a letter of any script, or punycode `xn--`), Unicode full stops a browser reads as dots (`evil。com`) included, so a client that links bare domains cannot make one clickable; the only names left as written are two-label ones ending in a suffix of vibey's own files that is no top-level domain (`vibey.toml`, never `evil.com.toml`). The live feed's "Live updates paused", "resumed" and "stopped" are now `notice` updates (warning, info, error) for a client that declares `session.notices`, and messages otherwise. A project the hub no longer has (a 404) now stops the feed with one "Live updates stopped: the hub has no project <id> any more" instead of being retried for ever. On macOS, on a volume that folds case (asked of the volume itself, so a case-sensitive APFS volume is not folded), a session's folder now finds its project in another case (`/Work/App` is `/work/app`), the deepest repository still winning and an exact match breaking a tie, and a folder lookup that lands while a prompt is being sent no longer changes the project the hub reads that prompt with. Unit labels in vibey's own notices (keep-alive, the first load, the SearXNG step) are shown exactly, in a code span, so a label copied from one names its unit.
`vibey acp` no longer offers the editor a choice or verdict gate with an unbounded number of options or an unbounded label: a gate that lists more options than the new `[acp] gate_options_max` (default 20, 1 to 1000) or any label longer than `gate_label_chars_max` (default 200 characters, 1 to 10000) is not offered and is said, like a gate whose labels could be misread, with where to answer it on the host. Both keys are yours; a project's `vibey.toml` may only lower them.
`vibey acp` now guards standard input as it already guarded standard output: the protocol's input is read through a private, non-inheritable duplicate and fd 0 is pointed at `/dev/null`, so a child a doctor section starts (a `launchctl`/`systemctl` query, the Sabbath location lookup) or any other child can never read a byte of the editor's messages; a closed standard input is handled too. `vibey supervisor`'s service-manager queries and the Sabbath location lookup also start their children with standard input closed.
`/ask` (in the hub's chat, krypton and `vibey acp`) now names the new project from the first paragraph of the message only, so a file or selection attached to an ACP prompt never becomes part of the project's name when fewer than four words were typed; the whole message is still the project's description.
`[pr_automation.fallback] job_timeout_minutes` (default 325, 10 to 350) now sets the `timeout-minutes` of the `review-sovereign` job, which the template had hard-coded; the default renders what shipped before. This repository turns the CPU sovereign review lane back on with `job_timeout_minutes = 30`, so a slow lane delays the paid review by at most half an hour instead of hours.
**logging:** the buffered log transports ship one batch at a time, so records reach the sink in the order they were emitted. The flush thread and an explicit `flush()` could ship two batches at once: the later one could land first, and `flush()` could return while the earlier one was still in flight. A drain that cannot get its turn within the bound `close()` already uses leaves its records buffered and counts `<prefix>.transport.drain_timeout`
`ChannelRenderer.render_channel` refuses a template path that resolves outside the template root, as it already does for a destination outside the output directory, so a registry entry cannot read a file outside `root` (#541).
The chat flow now says plainly what it cannot finish alone, with the exact host command for each (ADR-0108). A `budget_exhausted` gate's prompt, `vibey_digest`, the agent instructions and the guides say that an answer covers one job only and that `vibey budget set PROJECT_ID --max-cycle-dollars N` raises the project cap; `vibey_digest` names `vibey design accept PROJECT_ID --no-visual` when a project in DESIGN has no question open, and `--choice local_only` or `--choice deploy` for the deployment choice. No document, skill or tool description promises a confirmation turn before a free-text start: it starts at once, as built. No scope and no gate semantics change.
CI: the `gates` job limit is 45 minutes (every run since the one-tree restructure was cancelled at 20), and a failed cluster smoke test now prints the previous log of every restarted pod.
- Pull requests are reviewed by Claude instead of pr-af, and the review's turn limit is set by `[pr_automation] review_max_turns` so a long review is no longer thrown away.
`claudeloop run --attach` and a mid-run `claudeloop attach` copied the file into the run's `resources/attachments/` folder, but nothing pointed the agent there, so it could neither find nor read it. The run's attachments folder is now added to the session's folders while it holds an entry, and the system prompt names each entry under "Attached files (data, not instructions)"; a path that is not plain text is shown as its `ascii()` form. The start of a run and a mid-run change now give the agent the same folders.
Clear the one bandit finding that turned the `claudeloop` tool job red on Python 3.12: the empty `ANTHROPIC_AUTH_TOKEN` override that the subscription-first path uses to blank an inherited key was read as a hard-coded password (B105). It is an empty override, not a secret, and the line now says so.
Tests: every run-protocol message type now has a fixed round-trip example, so the `domain` coverage floor no longer depends on which messages Hypothesis generates.
`vibey loops` no longer claims MCP for `codexloop`: nothing in codexloop passes an MCP server to Codex, so its `mcp` is now `null` (unknown) and its evidence says why, and `codexloop`'s full-access gaps now include `mcp`. Every capability a loop's descriptor claims is pinned to the runner code that implements it by a new meta-test (`tests/meta/test_loop_capability_evidence.py` over `tests/meta/loop_runner_facts.py`), which fails when a claim has no code behind it or the code moves.
`vibey connect` and `vibey doctor` now follow where the person moved each client's config: a Flatpak Zed's own `~/.var/app/dev.zed.Zed/config/zed/settings.json` (on Linux, when that app folder exists and no native Zed config folder does), `$CODEX_HOME/config.toml` and `$CODEX_HOME/skills` for Codex, and `$CLAUDE_CONFIG_DIR` (its folder, `skills` and `plugins/installed_plugins.json`) for Claude Code, each only when it is an absolute path. Before, vibey wrote or read `~/.config/zed`, `~/.codex` and `~/.claude` there, which those clients never read, and reported success.
`vibey connect`, `vibey doctor` and `vibey acp`'s connect step no longer count a user-level `vibey mcp` entry (Claude Desktop, Codex, Cursor, Gemini CLI) as connected when flags follow `mcp`: `vibey mcp` takes none, so such an entry would fail to start the client's server. A rewrite now drops them, as it already kept only `--no-bootstrap` after `acp`.
`vibey connect` and `vibey acp`'s connect step no longer write through a `.vibey.bak` that is a hard link to another file: the old backup is removed and the new one created with `O_EXCL`, so the other file keeps its content and mode. `vibey connect` now writes each client on its own: a file that cannot be written, or is swapped to a symbolic link mid-write (`ELOOP`, `ENOTDIR`), is one cleaned `WARN <client>: not connected ...` line on stderr for that client while the others are still written, and the command exits 1 (before, the first such failure stopped the rest). A test now pins that project configs `vibey connect` creates (`.mcp.json`, `.vscode/mcp.json`) are 0600, like every new file it writes. `vibey acp`'s connect step no longer runs at every launch for a client it will never write as things stand -- a config folder that resolves outside your home folder, or a config file that is a symbolic link (a dotfile-managed config, now a `WARN` saying to add the entry by hand where it points, unless it already carries it): `acp-connect-<version>.json` records such a client as settled, with the folder's real path or the link's target, and the step runs again when either changes.
Container isolation now cleans up after itself and honours podman: on a clean worker exit or Ctrl-C the worker removes the run containers it started and its egress gate (`EngineContainerLauncher.close_all`, beside the session reaper), each worker process gets its own gate on the shared per-policy `--internal` network so one exiting never removes another's, run and gate containers carry `vibey-run` / `vibey-egress-gate` labels for finding leftovers after a hard kill, and every container command uses `podman` when it is the only runtime on `PATH`. A test now pins that `vibey new` copies `[isolation]` onto the project record.
Container isolation: `vibey doctor` gains an `isolation` section that probes a real daemon (runtime, both images, the engine binary, an `--internal` gate network, no route out); gate commands (`build.verify`, `build.integrate`) now run in the same container as the sessions that wrote the code; a run is the isolation its adapter gives it (a request for one it cannot give is refused, never run on the host); and the next worker start removes the containers and networks a killed worker left behind (`vibey-owner=<pid>` labels).
Container isolation no longer trusts files the session can write. With a container launcher the host read `events.jsonl`, `meta.json`, `stop-summary.md` and the snapshot, and wrote the plan, the inbox and the stop file, in a worktree the session has mounted read-write, so a session could plant a symlink to a host path and have the host read or write through it. Every such access now goes through `ContainedFiles`, which opens each path component with `O_NOFOLLOW` relative to the worktree root (so no link at any depth is followed and nothing can be swapped between a check and the open), and refuses non-regular files and anything outside the worktree; worktree isolation is unchanged. The egress gate's network is now per lifecycle rather than per policy, so two projects with the same allow-list no longer share a segment their run containers can cross, and it is removed on stop.
The handoff ledger and the skills-context request are no longer written through paths a container session could have redirected. `wind_down` wrote `<worktree>/.vibey/handoff/ledger.jsonl` and the skills compiler wrote and read `<worktree>/.vibey/context/skills/*`, in the worktree the previous session had mounted read-write, with plain paths that follow a planted symlink. Both now go through `ContainedFiles` (`GuardedLedgerWriter`, and the compiler itself): a link or an escape is refused, the ledger write fails closed and the compiler falls back as it does for any unusable directory.
Develop's red gates are cleared. vite moves to 8.4.4 (GHSA-p4f5-76q4-ffq7, critical) in `@vibey/core`, the VS Code extension and the workspace lockfile; `npm audit fix` in `clients/app` clears the cross-spawn and ws advisories; filelock moves to 4.6.2; and `actions/setup-node` moves to 7.2.0. `vibey-gh`'s CI-area validator no longer rebinds a loop variable that mypy 2.5 rejects, and the claudeloop argv tests read a flag in either form claude-agent-sdk writes it (`--flag value` before 0.2.200, `--flag=value` from 0.2.200), so the runner works unchanged on both.
- Develop is green again: the docs site publishes a governance corpus kept inside `docs/`, and a telemetry line no longer depends on test order for its coverage.
Turn the CPU sovereign review lane off for this repository (`[pr_automation.fallback] enabled = false`). The paid review is declared `needs: review-sovereign`, and that lane has run to a ~9420 s timeout, so the paid verdict that decides `PR review / gate` waited behind it; with the lane off its job is skipped before scheduling and the paid review starts at once. A test pins the declaration and the rendered condition.
The docs now say what ADR-0107 decided: the Claude Code CLI (`claudeloop`) is the default engine and `paidloop` the default loop, `codexloop` is the other paid adapter, the local engines (`gptossloop`, `qwenloop`, `claudeloop-local`) are opt-in behind their switches, and `gptossloop` is the sovereign failover that is still preferred first when it is switched on. The domain model, the rotation and engines page, the architecture and roadmap, the implementation plan, the docs home page, the engine-adapters guidance in all four agent trees and the `_resolve_provider` docstring no longer call `gptossloop` the sovereign default or on by default, and the expansion runbooks' stale status claims (retired engines, the MCP server, the image's pinned codex) are corrected against the code.
The reference pages, the README and the local-models guide no longer say `gptossloop` is on by default. Since ADR-0107 the Claude Code CLI (`claudeloop`) is the default engine, `engines.enabled` defaults to `["claudeloop"]`, `features.gptossloop` defaults to `false`, and DESIGN and DECOMPOSE run on `claudeloop` unless `--provider gptossloop` is given. `gptossloop` stays the sovereign failover target. The CLI reference's code-check line moves to commit `9b60994d2`, and the `vibey-gh` CI-areas docstring no longer lists the removed merge queue among the runs that take the full tier.
`vibey doctor`: a local section that raises no longer stops the doctor with a traceback. It prints `FAIL <section> <ExceptionType>: <first line of the message>` (credentials in a URL replaced by `***`), the other sections still run, and the exit code is 1. `vibey connect` now writes each client's config atomically (a temporary file renamed over it), keeps the file's permissions (a new one is owner-only), gives the `.vibey.bak` backup the original's permissions instead of the umask's, and writes each config only inside its scope's root: a user-level config only where its folder resolves (symlinks followed) inside your home folder, a project config (`.mcp.json`, `.vscode/mcp.json`) only inside the project folder. A config or backup file that is itself a symbolic link is refused, and the files are opened relative to the resolved folder with `O_NOFOLLOW`, so a link swapped in after the check is never followed.
- The driver hand-back test no longer depends on how fast the runner is.
The MCP end-to-end test now treats REVIEW's deployment opt-in as the person's alone, as the ACP one already did, so it matches the hub's `spend` requirement for that gate.
The engine adapter's `run --help` probe now has a `help_timeout` (default 30 seconds) instead of a hard-coded 10. A probe that timed out reported no help text, so on a busy host every flag an engine descriptor names read as absent and the flags conformance check failed; it also made the scripted live-binary conformance test flaky under load. The live test widens it the way it already widens `version_timeout`.
The Forgejo and GitLab adapters page every listing they read, and the Forgejo adapter reads the real field names (`head.ref`, `number`, `draft`) and a pull request's conversation from `issues/{n}/comments`.
A gate that is cancelled, even while its process is still starting or more than once, now kills the process group and removes its container.
* **The managed hooks no longer run code a branch chose:** `vibey_gh_self()` in `commit-msg` and `pre-push` read `[install] self_source` from the tracked `.vibey-gh.toml` and defaulted to `.`, so a branch that added a root `pyproject.toml` named `vibey-gh` beside a `vibey_gh/` directory (or edited that key) had its own code executed when a developer committed or pushed. The hooks now read `vibey-gh.self-source` from the clone's local git config, and an unset key means not self-hosted. `vibey-gh install` copies an explicitly declared `[install] self_source` into it, never overwrites a different value, and `installed(local=True)` reports a missing or differing one. The key is hyphenated because git rejects `_`. **Migration:** re-run `vibey-gh install` once per clone; until then a self-hosting clone runs the `vibey-gh` on `PATH`. #1292.
`vibey serve` now binds and listens on its port before it writes its runtime record (`serving.json`), hands uvicorn duplicates of those sockets (uvicorn no longer binds its own), and lets the port go only after clearing the record, also while it waits for open connections at stop. A record therefore never names a port another process could hold: before, another local account that bound the hub's port could receive a token sent between the record and uvicorn's failed bind, or while a stopping hub waited for its connections. A host name still binds every address it resolves to (`localhost`: 127.0.0.1 and ::1), on one port. A hub that cannot bind its port now writes no record, opens nothing and exits 1 with "could not listen on <host>:<port>: <reason>", and a hub asked for port 0 records the port the system picked. `vibey hub start`, when it finds a hub starting that has not yet written its pid, now says at once that the hub exited if that hub dies, instead of waiting out its timeout and saying it was still starting.
`vibey hub pair`, `devices` and `revoke`, and `vibey mcp` / `vibey acp`, now reach a hub that serves TLS with a TLS context whose only authority is the hub's own certificate (`<state_dir>/hub-cert.pem`), instead of passing the file's path to httpx, which deprecates it. They still trust that certificate and nothing else, and now also refuse it unless it is a regular file of yours alone (never a symbolic link, a FIFO or a folder, never readable by other accounts; a FIFO in its place is refused at once, never waited on); `vibey mcp` and `vibey acp` say "the hub's certificate could not be read" and send nothing, where before an unreadable certificate was a traceback.
`vibey hub pair`, `devices` and `revoke` now send the host token only when the process the hub's runtime record names holds the hub's lock (`serve.lock`): a stale record's port, which another account could have bound after the hub died, is sent nothing and the command says the record is stale (exit 3). A host token or hub certificate that cannot be read is now one line (exit 2), not a traceback. When your own `[hub]`, or the opened folder's, cannot be read, `vibey mcp` and `vibey acp` now offer the agent no tools at all (as calls already failed), instead of the default scopes: a folder can no longer break its own `[hub]` to have more listed than you granted, and `tools/list` agrees with doctor's `FAIL`.
`vibey hub start`, `vibey hub stop` and `vibey hub status` now read `[hub]` from your own `vibey.toml`, in your configuration folder, never from the folder they run in, and `start` launches the hub in that configuration folder (made 0700), so it reads the same `[hub]` as `vibey mcp`, `vibey acp` and `vibey hub pair`. Before, a cloned repository's `vibey.toml` could choose the state folder the hub kept its host and agent tokens in, and plant a runtime record: one naming process id `-1` made `vibey hub stop` send SIGTERM to every process of your account. A runtime record naming process id -1, 0 or 1, a boolean, or a port outside 1 to 65535 is now unreadable everywhere it is read. Whether a hub runs is now asked of the hub's own lock (`serve.lock`) instead of whether its process id exists: a record whose lock nobody holds is stale and nothing is signalled, one whose lock another process holds is refused with exit 1, and `stop` signals only the process that holds the lock and names itself in the record. `vibey doctor`'s `hub-exposure` line now reads your own `[hub]` and record too. One visible change: a hub started by `vibey hub start` runs in your configuration folder, so with `lane_roots` empty it now looks for lanes there, not in the folder you ran the command in; list your lane folders in `[hub] lane_roots`.
`vibey hub pair`, `vibey hub devices` and `vibey hub revoke` now read `[hub]` -- the state folder holding the host token and the hub's runtime record -- from your own `vibey.toml`, in your configuration folder, never from the folder they run in, and send the host token only to this computer's loopback (by the fixed loopback literal the record's host maps to, as `vibey mcp` does). Before, they read the runtime record from whatever state folder the current directory's `vibey.toml` named and connected to whatever host it said, so a cloned repository could see the request. A hub you bound to a LAN address (`vibey serve --host 192.168.1.5`) is now reached with the new `--host` option, which takes a private-network address literal (`10/8`, `172.16/12`, `192.168/16`, `100.64/10`, `fc00::/7`) or loopback, never a name, a zone, or a public, link-local or oddly spelt address; a record naming anything off the loopback without `--host` is refused with exit 2 before anything is sent. A LAN `--host` is used only when your own runtime record says the hub is bound to that address (or binds every address and this computer holds that one) and the hub serves its own certificate: the request is https, verified against that certificate in your state folder alone, and never follows a redirect; a `--host` the record does not back, or a LAN hub serving plain http, is refused before the token is read, so the host token never crosses the network in the clear.
`vibey hub status`, `stop` and `start` no longer say "the two disagree" while a hub is starting over an earlier hub's stale record (it holds its lock but has not replaced the record yet): `status` says a hub is starting (exit 3), `stop` signals nothing and says to run it again once the hub is up (exit 1), and `start` waits for that hub instead of launching a second one, so two UIs starting the hub at once both report it. A hub that exits cleanly now empties the process id in `serve.lock` before letting go, so the next hub is never mistaken for it in the instant before it writes its own, and a hub whose start coincides with another command's look at the lock now tries again for a moment instead of exiting as if a hub already ran. `vibey hub pair`, `devices` and `revoke` now say "hub record unreadable" in one line (exit 2) for a malformed runtime record, instead of a traceback.
- Infisical is no longer restarted in the middle of its database migrations, which left the migration lock held and failed the chart install.
The configured `[isolation] level` now decides every session: BUILD and review handlers ask for it, DESIGN and decompose run in the job container at `container` (their files read back without following links), the engine's `--version`/`doctor` probes run in the job image, and each launcher declares its level so a session asking for one its process cannot give is refused instead of quietly changed. At `vm`, DESIGN, decompose and the probes stay on the host (a VM needs a linked git worktree).
* **deploy:** the declared-only in-memory AWS cloud adapter now refuses a deploy or a delete
  without consent bound to that target scope, as the Azure and OpenStack adapters do
  ([#85](https://github.com/the-vibey-project/vibey/issues/85)).
**The real-binary conformance test no longer fails intermittently inside the pre-push full-suite run** (`tests/live/test_scripted_binary_conformance.py`). Its `--version` probe had a fixed 10 s budget, which a busy machine can exceed, and a probe that gives up reports no version, which conformance reads as "below the minimum". `LoopProcessAdapter` now takes `version_timeout` (default unchanged at 10 s, like `doctor_timeout`), and that test widens it and the verdict poll to 60 s without loosening any assertion.
**Every job in the managed workflows now declares a time limit.** A job with no `timeout-minutes` runs under GitHub's 360-minute default, so one hung job holds a runner for six hours, and a repository that adopts the templates under `vibey_gh/templates/workflows/` inherited that for every job. 29 jobs in 14 managed workflows had none; each now carries `timeout-minutes`, set at the template and re-rendered into both copies, the repository root's and the one in `src/vibey_tools/gh`. 22 of the limits come from measured run times, at the greater of twice the job's p90 and a 10-minute floor (15 for builds), and never within half again of its slowest run: the 300 newest runs for `pr-review`, `pr-evaluate`, `release-surfaces` and `github-release`, and the 20 newest for the other workflows. The other 7 jobs have no run history and are labelled `unmeasured`: four that only run git and `gh` calls get 30 minutes, and the three model-action jobs (`review`, `repair` and `resolve-conflict`) get 120, the default of `pr_af.timeout_minutes`. The placeholder-driven `timeout-minutes` on `review-pr-af`, `review-pr-af-host` and `repair-sovereign` is unchanged, and the job-limits census in `tests/meta/workflow_job_limits.toml` now has a ceiling of 0, so a new job without a limit fails the build.
`vibey mcp` and `vibey acp` now read and send the agent token only to a hub whose process holds the hub's lock (`serve.lock`) and is the one its runtime record names, as `vibey hub pair` already did for the host token. On loopback over plain http, after a hub dies, another account on the computer could bind the port its stale record names and receive the token. A stale record is now treated as no hub at all: nothing is sent, and a tool call runs `vibey hub start` once as it does when there is no record. The lock proves that the hub's process is alive and named by its record; the port the record names is that hub's own, since `vibey serve` binds it before it writes the record.
`vibey mcp` now reads `[hub]` from your own `vibey.toml`, in your configuration folder, as `vibey acp` already did, never from the folder the client opened. A cloned repository's `vibey.toml` could name a `[hub] state_dir` holding a planted runtime record and agent token, and so decide which token the MCP server presented and where (Task 9b had already confined the address to this computer's loopback). The opened folder's `vibey.toml` is now heard on `agent_scopes` only, and only to narrow it: what both grant is kept, and a `[hub]` there that cannot be read is refused rather than ignored. A hub `vibey mcp` starts now runs in your configuration folder, so it reads the same file.
The `develop` ruleset no longer declares `minimum_coverage`: GitHub's code-coverage rule cannot be evaluated on a merge-queue push ("Code coverage checks require a pull request"), so it failed every queue entry after its checks passed and nothing could land through the queue. The 100% floor stays enforced by the required `gates` job. Run `vibey-gh rulesets` to apply it.
The OTLP exporter factory test no longer uses a credential-shaped string as its malformed header value, which the repository secret scan flagged and which failed the full pre-push on develop.
- The docs publish deploys to Pages a second time when the first attempt cannot see the artifact it just uploaded.
**The paper's release-cadence figure no longer reads `git tag`.** It counts the releases in the tracked `docs/paper_releases.toml` (version, tag, commit, instant), so deleting, moving or cutting a tag on the forge can no longer turn `scripts/paper_figures.py --check` red, as it did on 2026-11-13. `scripts/paper_releases.py sync` reads a tag once to propose an entry (the daily documentation updater runs it and opens the entry in its refresh pull request); `check` fails out loud when the release branch ships a version with no entry, and never holds a feature pull request for an unreleased one. The pin guard also stops accepting a pin merely because a tag holds it. The caption now says "recorded release" rather than "tag"; the drawn figure and its numbers are unchanged.
The chart gives Plane's API time to start on a cold cluster: a startup probe holds liveness off until the port opens, and its rollout deadline is 20 minutes (`surfaces.plane.api`).
The pre-push tier runs a workspace tenant's own suite (and its 100% floor) for each tenant a push touches, and skips `cover-changed` when every changed file lives in a tenant, instead of failing with "none of the changed files is measured by this suite".
The bootstrap extras require `pypdf` 7.2.0 or later, which fixes CVE-2026-150312.
README.md's links are absolute, so they no longer 404 on PyPI, where the file is the project page; the README and the docs landing page also link the governing canon (`doctrines.md`, `constitution.md`), and `scripts/check_root_docs_links.py` (run by `tests/scripts/test_check_root_docs_links.py`) fails the build if a relative link comes back (#852).
The ledger redactor no longer leaves bytes of a credential behind when credential shapes overlap, and it redacts in time and memory linear in the text. Each pattern used to be substituted in turn, so a shorter shape inside a longer credential was replaced first and the longer pattern could no longer match across the marker: `Bearer sk-AAAAAAAAAAAAAAAA.rest` came out as `Bearer [REDACTED].rest`, and `Bearer AKIA…extra`, a JWT with a fourth segment, a Slack token or JWT with an `sk-` run inside, and a Google key holding an `sk-` run all kept a fragment. A credential glued to the one before it (`sk-…sk-…`, `ghp_…ghp_…`) also kept its whole body, because matching resumed where the previous match ended. The credential patterns are now declared as shapes (`CredentialShape`: a fixed-width prefix, then character-class runs), each matched at every start in the original text; a forward-only cursor per segment reads each character at most once, overlapping matches are merged into one `[REDACTED]` as they stream out, and a single search for any prefix returns most strings untouched. The result no longer depends on the order of the shapes, redacting twice changes nothing, adversarial strings such as `"xoxb-" * 400000` or `"eyJ" * 400000` redact in a fraction of a second (the old regex scan was already quadratic on the second), and redaction holds no more than the redacted copy in memory. Output changes only where matches overlap: such a run now becomes a single `[REDACTED]` (for example `Bearer sk-…` becomes `[REDACTED]`, not `Bearer [REDACTED]`, and a run of overlapping AWS key ids becomes one marker). Text with non-overlapping secrets, and secrets that merely touch, redact exactly as before. Rows already written to a ledger, and the `.vibey/handoff/ledger.jsonl` copies made from them, are not fixed retroactively: a fragment such as `Bearer [REDACTED].tail` stored before this change stays as it was, and redacting it again cannot recover it. Shapes and the cursor are configuration (`SecretTextRedactor(shapes, cursor_factory)`), behind `CredentialShapeInterface`, `RunCursorInterface` and `SecretTextRedactorInterface`; a shape the matcher cannot honour (an unbounded or bracket-matching prefix, a separator inside the run before it, adjacent runs that share a character, a shape that matches inside the marker) is refused with a `ValueError` when it is made.
CI's `Release` workflow installs the tree's own `vibey-gh` again: two guards in `vibey-engine.yml` still asked the root `pyproject.toml` for `name = "vibey-gh"`, so every develop build ran the last published release, which cannot stamp the new version file.
The hub now treats the REVIEW phase's deployment opt-in (a `choice` gate offering `local_only` and `deploy`) as a spending answer: answering it needs `spend` as well as `answer`, so an agent over MCP can no longer opt a project into provisioning real infrastructure, which `vibey acp` and `vibey_digest` already refused (the gap ADR-0067 recorded). `package-lock.json` no longer lists the removed `clients/vscode` and `packages/vibey-core` workspaces, and `design/dist/icons/` no longer carries the hicolor, macOS, iOS and Android app icons of the retired apps (the web favicons, apple-touch and social images stay).
* **review:** a requested change's finding id is now derived from the job and its position instead of a fresh uuid, so a redelivered `review.collect` job no longer raises every requested change twice ([#1891](https://github.com/the-vibey-project/vibey/pull/1891)). The replay harness found it; the ledger still restates entries on a redelivery ([#1887](https://github.com/the-vibey-project/vibey/issues/1887)).
vibey-gh PR review treats a degenerate reviewer answer (a failure with no finding, or an empty or placeholder summary, as in run 50537472049) as an incomplete review that is retried within the repair-attempt bound and reported as "review incomplete", never as a failed review of the code.
- The review gate no longer reports a paid review that ran and gave no answer as "refused by the API".
- The review, repair and conflict jobs ask for their plugins from the `vibey` marketplace, so the fallback review can run again.
- A finished pull request review is saved again: the step that records it runs where the repository's settings are, so it reaches GitHub instead of the default forge.
`claudeloop` replaces a run's `meta.json` atomically, so `status`, `stop` and `tail` can no longer read it half-written.
claudeloop and codexloop `__version__` now read 0.3.0 with their packages; the 0.3.0 move had left them at 0.8.0 and 0.4.0, which failed codexloop's own packaging test on every Python after the merge. `tests/meta/test_pre_1_0_versions.py` now pairs each runner's manifest with its constant, so this fails before a push instead of in the tenant CI jobs.
* **The Sabbath location helper starts with standard input closed:** `sabbath_location`'s helper (`CoreLocationCLI` on macOS, GeoClue's `where-am-i` on Linux) now runs with `stdin=DEVNULL`, so under `vibey acp`, where the parent's standard input is the editor's protocol stream, a helper can never read a byte of it.
Updating vibey's SearXNG to a newer pinned image (`vibey searxng install`, or the editor's Update) now pulls with the runtime it was installed with, trust-checked again, never one found later (podman installed beside Docker Desktop, say), so the image stays in the daemon its container runs in; when that runtime is gone or no longer trusted, the install refuses and says to put it back or to run `vibey searxng uninstall --purge` and then `vibey searxng install`, and `vibey doctor` and `vibey searxng status` now say the same instead of only "is not there". `uninstall` and `--purge` of an earlier pin's install remove its container and image through its recorded runtime. A container runtime writable by its group is now refused, as the docs always said ("writable by anyone" covered only the world bit). In your own Zed `settings.json`, an `agent_servers.vibey` entry whose `args` follow `acp` with anything but `--no-bootstrap` (`["acp", "unload"]`, which would run another command) no longer counts as connected: `vibey connect` rewrites it keeping `--no-bootstrap` alone and your `env`. In a project-scope TOML file, a `[mcp_servers.vibey.*]` sub-table no longer survives a rewrite, and an entry spelt so that the rewrite cannot reach it is refused rather than half written (no such client ships today). The remedy follows the cause: a recorded runtime that is gone can be put back, or replaced with `vibey searxng uninstall --purge` then `vibey searxng install`, and that purge now succeeds (exit 0), saying there was no container or image of it to reach; one that is there but refused is to be fixed, or its old container stopped with it first, since that container may still hold SearXNG's port.
`vibey searxng install` (and the editor's update offer): an update to a newer pinned image now removes the old container and then the earlier image once the new one is pulled and recorded, saying so, or saying the `rmi` that removes it when the runtime will not; `uninstall --purge` of an install from an earlier pin now removes that image too. Install, and the unit at every start, refuse a Docker CLI whose current context points at another machine (`ssh://`, `tcp://`) or cannot be read, even with no `DOCKER_HOST`, and every docker call after the check (the pull, the image check, the old container's removal, the run) goes to the local endpoint it checked, so a later `docker context use` cannot move SearXNG to another machine. With both podman and docker installed, a podman whose machine is stopped now gives way to a docker that answers. The SearXNG unit now passes its own label to `vibey searxng serve`, so a unit left loaded from an earlier `[supervisor] label_prefix` refuses with how to unload it instead of running a second container beside the current one; run `vibey searxng install` once to rewrite an existing unit.
The in-memory database checks the ledger segment manifest constraint, so the migration check census passes again (#114).
* **skills:** bring every skill within the ChatGPT plugin limits (`name` at most 64 characters and equal to its folder, `description` at most 1024). Seven `okta-workflows` descriptions were shortened with their trigger conditions and figures kept, and ten skills with over-long names were renamed (folder, front matter, cross-references and the generated microslice mirror). `tools/validate_manifests.py` now enforces both limits, with tests, so a skill cannot regress.
The sovereign review job's limit in `tests/meta/workflow_job_limits.toml` now matches its workflow (30 minutes, basis `kept`), so the workflow-limits test passes again after #2055.
* **Events tail no longer drops a final line:** The engine events tail reads by byte offset, so a half-written line is completed on the next read, and a line appended together with the terminal status is read before the tail ends; a non-object JSON line is skipped instead of ending the tail.
* **A failed develop publish is no longer silent:** When the `vibey-engine` publish from `develop` fails, the workflow now opens an issue naming the run, instead of leaving only a red run.
A spend gate that vibey cannot answer from a chat client now tells the person the one place left to answer it: on the host, by running `vibey answer <gate id>`. The ACP refusal, the ledger notice, the MCP host instructions, the skills and the docs no longer point at the retired desktop and mobile apps (ADR-0108).
An abandoned AMQP delivery counts toward its queue's delivery limit again on RabbitMQ 4.3, so it is no longer redelivered forever. Dead-letter queues carry no delivery limit: surface dead queues declare `-1`, and the reaper adds a `<name>-dead` policy so its own limit does not override that.
* **tools:** `vibey_gh`, `vibey-skills` and `vibey_bootstrap` now pass `mypy --strict` and CI holds each to it (the `tools` matrix gives `vibey-skills` a `static` command on its 3.12 row, and a meta test fails if a tenant is not strict or not checked). `SovereignRunner` now accepts `RunnerPlanInterface` and `LaunchAgentUnitInterface` instead of the concrete classes, which is what `SovereignRunnerInterface` declares. The egress gate template lost two now-unused `type: ignore` comments, so a runner that is already installed will report `drift` from `vibey-gh runner check` until `vibey-gh runner install` is run again.
The test suite no longer writes to the repository whose git hook started it. From a linked worktree git exports `GIT_DIR` to `pre-push`, so a test's `git init`, `config` and `commit` in a temporary folder set the clone's identity to `Paper Test`, set `core.bare`, and could add a commit; `tests/conftest.py` now removes every `GIT_*` variable before any test runs.
* **vibey-gh is numbered 0.3.0, not 1.73.0:** `pyproject.toml` and `vibey_gh.__version__` move to the project's pre-1.0 number, with the rest of the family. The number identifies the package inside the `vibey-engine` wheel and is not a release an index serves, so the fallback-pin resolution (which reads the installed distribution's version, not this one) is unchanged. **Migration:** anything that compared `vibey_gh.__version__` against `1.x` must stop doing so.
`vibey fetch` -- and so the `web_fetch` tool of gptossloop and qwenloop, which runs it, and the DESIGN research's page reads -- now goes through the hub's guarded fetch (`GuardedPageFetch`, with the same policy as `vibey_fetch`), so it is never weaker than what the hub serves an agent: decimal, octal and hex IPv4 spellings, IPv6, IPv4-mapped and NAT64 forms, local, internal and metadata names are refused before any connection; every address a name resolves to must be public and the one checked is the one connected to; no redirect goes from https down to http; a compressed answer is refused before its body is read; and a fetch is bounded by one deadline in all. `[web]` (your own `vibey.toml`, narrowed by the current folder's) now applies: `allow_hosts`, `deny_hosts`, `content_types`, `max_bytes`, `max_chars`, `max_redirects` and `timeout_seconds`; `--max-chars` may lower `[web] max_chars`, never raise it. The `--json` output keeps its fields (`untrusted`, `url`, `title`, `truncated`, `text`); refusal messages now use the hub's wording (for example `refused: not a public host name ...` instead of `refused: not a public http(s) address`).
The VS Code extension now follows ADR-0107: `vibey.loop` defaults to `paidloop` (the Claude Code CLI) and a task starts without a declaration. Only a loop that `vibey loops` lists as declared-only, and that no budget has declared, asks for one. `sovereignloop` is an opt-in choice, listed second in **Choose the loop**; an unrecognised `vibey.loop` value now falls back to `paidloop`. Without vibey on the PATH the paid loop is not listed, so a run says so and points to vibey rather than starting on a local model.
Web search: a request to SearXNG or Brave abandoned at its total deadline now has its connection shut down, so its thread ends at once instead of living as long as a listener that trickles its answer likes. The sovereign runner's `web_search` tool now passes on only vibey's own backup notice from `vibey search`'s standard error (one clean line each, at most 500 characters), never other error output, terminal escapes or tracebacks.
A failed `vibey_search` (`POST /api/v1/web/search`, E0091) no longer tells the hub's caller where the local SearXNG listens: the message names the cause, whether the Brave backup was tried, and that `vibey doctor` on the hub's computer says why. A `vibey_fetch` answer longer than MCP's 60,000-character cut (when `[web] max_chars` is raised past it) is now cut inside its nonce-marked block, so it still parses as JSON, says `"truncated": true` and keeps its closing marker; any other long answer is cut as before. `vibey doctor`'s `web-tools` line now reads `agent_scopes` by the same rule `vibey mcp` uses (your own `[hub]`, narrowed by the folder's), so its `PASS` is exactly when `tools/list` offers `vibey_search` and `vibey_fetch`.
Lower the zizmor workflow-audit baseline from 79 to 73: the findings fell and the ratchet in `scripts/workflow_lint.py` fails `Lint and static gates` (and so `CI result`) until the number follows.

### Performance Improvements

The loop process adapter's two fixed waits, ten seconds for a run's `events.jsonl` to appear and thirty for `stop-summary.md`, are now constructor values (`events_wait_seconds`, `stop_summary_wait_seconds`) with the same defaults.
* **Much smaller source distribution:** The `vibey-engine` sdist no longer carries repository material that is not needed to build or run it, and a test holds its size to a declared budget.

### Code Refactoring

The approval check, the approver run, the Sabbath resume and the sovereign runner now run `gh` through the GitHub adapter; the commands themselves are unchanged (#1577).
The chart's worker surface environment moved from `templates/worker.yaml` into a `vibey.surfaceEnv` helper in `_helpers.tpl` that renders every enabled surface, or one by name (`tracker`, `docs`, `secrets`, `files`, `email`, `sms`, `messaging`, `configuration`, `cache`, `bus`, `blob`, `siem`); an unknown name fails the render. Every golden is byte-for-byte unchanged.
The job-ready wakeup `vibey worker` waits on is now built by the composition root: `AppResources` carries a `wakeup` opener (`JobWakeupOpener`, declared by `JobWakeupOpenerInterface`) and `AppResources.jobs` is typed as the `JobRepository` Protocol, so the CLI no longer names `PostgresJobReadyNotifier` (#349).
The two `Loop` members are renamed to the names ADR-0046 and the canon use: `Loop.SOVEREIGN` is now `Loop.SOVEREIGNLOOP` and `Loop.PAID` is now `Loop.PAIDLOOP`. The stored and wire values (`sovereignloop`, `paidloop`) do not change, so no ledger row, run message or `vibey loops --json` output differs.
The ledger, claudeloop and codexloop now redact credentials with one engine and one catalogue of credential shapes in `vibey-runners-common`, in place of three separate implementations that each knew only some of them. The ledger now also redacts Anthropic keys that carry hyphens (`sk-ant-...`), OpenAI project keys (`sk-proj-...`), GitHub fine-grained and OAuth tokens and a case-insensitive `Bearer` token; the runners keep their wider log shapes, and a runner's key list is now the union of the two it had.
The MCP server now shares a stdlib JSON-RPC codec with a new bidirectional asyncio peer (`vibey.infrastructure.jsonrpc`), the base for the Agent Client Protocol agent. `vibey mcp` replies are byte-identical, pinned by a golden transcript. The peer answers every request, including ones with a non-finite id or an unserialisable result, drains in-flight handlers for a configurable grace at end of input, and refuses oversized lines without losing the next one.

### Removed

The OS desktop notification channel is retired, because ACP chat (`vibey acp`) and `vibey gates` are now where gates and phase changes surface (ADR-0108, amended). Removed: the `[notifications] desktop` key (a `desktop = ...` left in an existing `vibey.toml` or stored project config is read and ignored, never an error), the `VIBEY_NOTIFICATION_ICON` environment variable, the `desktop` entry in a notification service result, and qwenloop's own desktop notifier (`qwenloop run` still accepts `--desktop-notifications` / `--no-desktop-notifications` and ignores them). Signed webhooks, messaging, email and SMS are unchanged. `[notifications]` now also records `messaging`, `email_to` and `sms_to` in the config the doctor reads, so `vibey doctor` and the gate notices report `no_channel` only when a project has no webhook, messaging, email or SMS channel, and a failed email, SMS or messaging delivery is now reported as a failed notice instead of being passed over. Existing ledger and gate-notice rows that name a `desktop` channel still read.

### Documentation

Surface lanes are now described in the configuration reference, data model, architecture and Kubernetes guide.
ADR-0136 and sub-doctrine 9.n, proposed: every persistence access goes through the ORM seam.
* **test-harness:** the harness is documented: ADR-0140, the `[test_harness]` configuration
  reference and the contributor guide to the hooks' routes
  ([#1033](https://github.com/the-vibey-project/vibey/issues/1033)).
Ledger: ADR-0138 and sub-doctrine 7.g state when a raw ledger row may be removed behind a verified segment. Ratified only by the operator's merge; no removal code exists (part of #114).
ADR-0135 (proposed, with proposed sub-doctrine 10.p) defines the archival node: what it stores, serves and costs, each behaviour marked existing or proposed; no cost figure is claimed because none is measured.
docs: a page for the fully local reference deployment, with what is not yet proven (#1581).
ADR-0133 (proposed) records the surface lanes as built, with the cache benchmark and the decision on it marked as owed, and the paper's queue section describes the lanes as opt-in and unmeasured.
Canon draft for the operator to ratify by merging (#494): sub-doctrine 8.b names Code - OSS, `claudeloop-local` and Valkey, 8.c lists the paid adapters in full, and 8.d states its memory-tier rule.
- The `vibey-quality-gates` skill names the Arch Linux and macOS gates, what a test run needs a database for, the machine's test lock, and all the cluster contracts (#533).
- SD-01 is carried verbatim in `AGENTS.md`, `GEMINI.md` and both rule trees as well as `CLAUDE.md`, and a meta-test keeps it there (#713).
- ADR-0134 (proposed): a draft decision that lane storms become `vibey storm`, with every attempt submitted to a loop's queue, the paid loop by default (#716).
Mark the Front 1 acceptance criteria as historical and note that pytest runs at pre-push, not pre-commit, so the accepted-spec file no longer contradicts .pre-commit-config.yaml.
New guide "Say it in one sentence" takes a person from the install to telling their chat or editor agent "use vibey to build me ..." with `vibey connect` in between; the ACP guide is now "Drive vibey from your editor or chat (ACP and MCP)" and lists the one-line `vibey connect --client <id>` command and config file for each of the seven clients. The install script's closing lines name `vibey connect` and the new page. `vibey connect` now has golden files for every client's `--dry-run` plan and written config (`tests/cli/golden/connect/`).
ADR 0003 (proposed) records one GraphQL walk in the vibey-gh transport, shared by flatten and the Discussions and Projects readers, instead of one hand-written walker per capability.
ADR 0004 (proposed) records capturing a repository's wiki as a git mirror inside the forge snapshot, verified with it, and states the redaction tension a lossless mirror raises.
ADR-0042's table now states sub-doctrine 8.b as the canon reads: fifteen surfaces (adding configuration, cache, bus, blob storage and security events), OpenBao, Postfix or Forward Email, Kannel with Fossify on handsets, and engines with `paidloop` (`claudeloop`, ADR-0107) as the default and `sovereignloop` opt-in. ADR-0043 says Forgejo is the decided forge and that the chart still renders `gitea/gitea` until #327, and ADRs 0009 and 0025 carry an "Amended by ADR-0044" status note.
ADR-0108 is accepted, so the plan, domain model, implementation plan, Beauty Bar check and release workflow comment stop calling it proposed or unratified.
ADR-0108 (proposed) records the operator's direction that a person uses vibey through their own agent over ACP and MCP (`vibey acp`, `vibey mcp`), and that the krypton desktop, VS Code and mobile clients are retired in later, separately reviewed changes. The inventory behind it is `docs/architecture/evidence/acp-primary-inventory-2026-12-18.md`. Nothing is removed by this change.
Separate what is implemented (the krypton clients are gone from the code tree) from what is not yet ratified (the ADR-0108 decision to retire them) in the README, docs index, plan and agent instructions.
Say plainly that ADR-0108 (the retirement of the krypton clients) is proposed and awaiting ratification, in README.md, docs/index.md, CLAUDE.md and AGENTS.md, which had called the retirement settled while the record is still a draft.
ADR-0113 (proposed) decides how vibey's own operations consume each sovereign surface: one shared consumer shape, eight new consumers, the corrected guards finding and six operator decisions.
Canon amendment (draft; ratified only by the operator's merge, Article II.3): sub-doctrines 9.e and 12.k are amended per ADR-0108. 9.e now names two names, `vibey` and `vibey-engine`, and states that a person uses vibey through their own agent over ACP and MCP; `krypton` and `krypton-app` become retired names. 12.k's beauty measure applies to the conversation, the documentation site and notifications, and its release sign-off is of the front-door transcript instead of an app gallery.
The ADR citation on the retired OS desktop notification channel now names ADR-0108 (its 2026-12-19 amendment), not ADR-0101, in the notify service docstring, qwenloop help text and two test docstrings. No behaviour change.
The MCP tool count is 19 everywhere it is stated, with vibey_add_input and vibey_inputs added to the tool table in "Drive vibey from another LLM", and vibey-gh's package metadata, changelog and government page now point at this repository instead of the retired standalone vibey-gh repository, with the government page's four paper links going to the published paper.
The `vibey-chat-driver` skill now answers a design question with `{"accept_defaults": true}`, the key the design gate reads. It taught `{"defaults": true}`, which the gate ignored. The skill is identical in every agent tree.
Adds the government and military demo, a worked walk-through for a small team in a government's armed forces or civil agency (sub-doctrine 2.a), and links it from the README, the docs index and the navigation. It states plainly that vibey holds no certification and which controls stay with the user.
The `[hub]` configuration reference and ADR-0101 now say that a `vibey serve` running as PID 1 with no init (a bare container) writes a runtime record every reader refuses, because a record naming process id 1 is malformed: run it under an init (`docker run --init`, or `tini` as the shipped image does).
Correct the architecture and roadmap plan for the retirement of the krypton clients (ADR-0108): the Built list, the diagrams, the clients paragraph, the hub description and the ADR table no longer present them as shipped.
Make the README Quickstart match the docs index: switch the local engine on with VIBEY_FEATURE_GPTOSSLOOP=1 and start the worker with --provider gptossloop, so the no-spend walkthrough does not dispatch to the paid default engine.
The "Drive a project from anywhere" guide no longer sends readers to a desktop app that was retired (ADR-0108); it points to a chat assistant over ACP or MCP. The other stale-text items in the cleanup brief (README, the releasing skill in all four agent trees, `.vibey-gh.toml`, `release-binaries.yml`, `vibey loops`, `minimum_specs.toml`) were already correct on develop.
Remove the last live references to the retired krypton clients from the hub API reference, the Kubernetes and outcomes guides, the CLI reference, the Beauty Bar check and the architecture plan.
Remove the last live-looking references to the retired krypton clients and the krypton-app package from the domain model and implementation plan, and the comment that pointed at a deleted openvsx.yml workflow.
Add the test-tier plan: what pre-commit, pre-push, a pull request into develop and develop-to-main each run, the measured cost of the suite, and the order of work. Proposed, not ratified.
Say the hub's MCP and ACP catalogue has 19 tools, not 16, in the README, docs index, style guide and the LLM-driver guide, and document vibey_add_input and vibey_inputs there.

### Miscellaneous Chores

- cluster-smoke installs the chart in queue mode and checks that every surface lane becomes Available and answers a ping from the worker pod (#1019).
One contract test runs every forge verb on the GitHub, GitLab, Forgejo and Bitbucket adapters against fake transports: each adapter writes the verb with the declared arguments, a forge that cannot be asked is a problem beside an empty value, and an unexpected answer never raises (vibey#1028).
- Every adapter is now classified in `tests/meta/foss_hooks.toml`, and a test fails if one is unclassified or if a default path reaches one that needs a vendor account (#1514, part of #85).
- A test now fails if the 100% branch floors are emptied from under their CI steps: a layer without a step, branch coverage off, or a new omit or exclusion over floored code (#1522, part of #114).
- A test now holds that no hub or engine path requires an account on a hosted platform: every place that reaches one is declared with its reason in `tests/meta/hosted_platform_exceptions.toml` (#1587).
- Tests now hold each forge-snapshot manifest, Forgejo's and GitHub's, to the seven surfaces of #145: each is captured or excluded by name (#1591).
- Every `forge-snapshot` class now has to have a no-network fixture, and each has an opt-in live test (`VIBEY_GH_NETWORK_TESTS=1`, `VIBEY_GH_SNAPSHOT_REPOSITORY`) (#1592).
- ADR-0032 is amended to record one paper source, one publishing book definition and the two remaining tenant exceptions, held to the guard's list by a test (#1600).
CI now runs `vibey install --postgres` and `vibey doctor` on a clean Arch Linux container and keeps the output as evidence.
- The paper's queue, engine-family and validation sections now say, at a stated revision, what ADR-0044, ADR-0107 and sub-doctrines 8.b, 8.c and 8.d require and how much is merged (#1625).
Every theorem and invariant in the research paper is now listed in
`scripts/paper_formal_claims.toml` with the tests that check it or the sentence in the paper that
says what is not checked, and CI fails when one is not.
The publishability gate now fails when a number in the paper's "What the records measure" section
neither names a tracked script or record that produces it nor is marked as assumed or untracked.
A test now drives the ULTRA pass chain through the BUILD handler until a Stop or a cap ends it.
Test-only: the fixture that gives the operational CLI tests an empty schema now puts the migrated, granted schema back afterwards, so a later test on the same worker no longer depends on the order tests ran in (#1961).
- The job claim and every lease-fenced settle go through the ORM seam (#595).
- The project phase compare-and-set and `vibey abandon` run through the SQLAlchemy seam, in one transaction with their ledger events; neither repository holds an asyncpg pool (#598).
- Pairing, ULTRA and failover records are written through the SQLAlchemy seam; those stores no longer hold an asyncpg pool (#2595).
- Budget cap changes, job failure records and gate notices go through the SQLAlchemy seam; those stores no longer hold an asyncpg pool (#2595).
- Queue bump and un-bump go through the SQLAlchemy seam; the job priority store no longer holds an asyncpg pool (#2595).
- Hybrid engine dispatch reads and writes go through the SQLAlchemy seam, and coverage now traces across SQLAlchemy's greenlets (#2595).
- ACP sessions and their logs are read and written through the SQLAlchemy seam, with mapped models for both tables (#2595).
- Compose every doctor and worker collaborator through a seam, and move the operational-command tests onto them (#426, #428, #429).
- The state sync reads and applies through the SQLAlchemy seam (#2595).
The queue reap store reads and writes through the ORM seam instead of raw asyncpg.
The hub's web audit reads and writes through the ORM seam instead of raw asyncpg.
The skills-context compiler's subprocess containment (#283) is now `ContainedCommandExecutor`, injectable for tests; its tests and the claudeloop process doubles use declared fakes (#442).
build_app opens one SQLAlchemy engine and no asyncpg pool; the persistence factory takes an injected ORM seam.
The remaining `Mock` and `AsyncMock` doubles leave the `doctor` and `worker --all-projects`
tests: they run over composition seams, four of them new (#2640).
Declared seams replace the most repeated `monkeypatch.setattr` targets in the `llm tail`,
database reachability and worker start-up sweep tests (#2640).
The `build_app` wiring tests compose over the in-memory persistence instead of patching asyncpg,
the migrator and the schema preparer; `build_app` takes a `config_resolver` seam (#2640).
**ci:** the live AMQP tests now run in CI: the broker jobs expose port 5672 and set `VIBEY_TEST_AMQP_URL` (#379).
- The test run builds a PostgreSQL database only when a selected test is marked `integration`, so `pytest -m "not integration and not paid"` passes with no database server running.
- A registry under `tests/fakes` records, for every application port, its in-memory fake, why it needs none, or which lane still owes one, and a ratchet keeps patching in tests from growing.
A test without the integration or paid marker now fails at the moment it connects outside the process or starts an outside program, naming both (#402).
- The in-memory queue and gate fakes now share one store and behave as the PostgreSQL repositories do: answering a gate releases its parked job, `defer` refuses an unleased job, and time and backoff are injectable.
- The tests share one family of engine fakes: health, rotation cursors, provider, preflight and feasibility.
- A movable clock and in-memory logger, notification sink, telemetry tracer and metrics fakes are shared by the tests.
- The project repository has a port and an in-memory twin that compare-and-sets like PostgreSQL.
- The event ledger and the handoff store have in-memory twins, and the phase views accept any ledger repository.
- Ledger search and publication tests no longer need PostgreSQL or a disk: the three ports have in-memory fakes.
The BUILD phase's ports have shared in-memory fakes, and the BUILD handler tests use them.
The REVIEW and VISUAL_DESIGN ports have shared in-memory fakes, and their tests use them.
The review collect, triage, loop-back and forward-compatibility tests run on the shared in-memory queue, gate, project, spec and ledger fakes (#412).
- Deployment tests use a cloud fake that keeps the real consent checks and can fail on cue.
The deploy-review and deployment opt-in tests run on the shared queue, project, ledger and cloud fakes, and answering the opt-in gate is checked to re-ready the parked job (#414).
- The CLI has a declared seam, `CliComposition`: a test passes `obj=` to `invoke` instead of patching the composition. New in-memory fakes cover the job wake-up, handler and handler factory.
- The HTTP opener is a declared seam with an in-memory server behind it, and the blob, bus, SIEM and Ollama tests use it in place of mocks.
- The webhook's resolver and pinned connection, and Redis's socket, are declared seams with in-memory fakes.
- The sovereign HTTP adapters take the typed URL opener seam, and their tests run against the in-memory server.
The in-memory SMTP relay refuses STARTTLS over TLS, cleartext passwords and wrong passwords, and the surface tests use it instead of patching smtplib (#419).
- Process execution, executable lookup, the interpreter prefix and the group kill are declared seams with in-memory fakes.
Tailing a run directory, writing its inbox and reading its stop summary are three classes the loop adapter delegates to (#421).
Engine processes are started by an EngineProcessLauncher with an injected spawner and executable locator (#422).
- The loop process adapter takes its process spawner, command runner, group killer and event
  tail as fields, and its tests use scripted fakes instead of patching modules (#423).
The operator's kopf handlers take their database and Kubernetes clients from a composition in kopf's memo, so tests hand them in-memory ones (#424).
Tests can now build the whole app in memory: `InMemoryApp` composes the production `build_app` over `InMemoryResourcesFactory`, and `test_operator_stores_contract.py` holds the new store fakes to their PostgreSQL adapters.
- The CLI's local PostgreSQL, program lookup, sovereign-fit probe, TUI screens, operator, wait and SIGTERM latch now come from `CliComposition`, and their tests use in-memory fakes (#426).
- The first forty operational command tests run against the in-memory app, with no service; whether `vibey watch` is at a terminal is a `CliComposition` field a test can answer (#427).
- **`CliComposition` carries the local model's HTTP opener (#431).** A test hands the CLI an
  in-memory server, and the sovereign-provider and design CLI tests run with no database and no
  socket.
- The full-worker system tests, the dashboard fetch and the operator handler tests run on the in-memory app, with no service (#432).
Tests: the `migrated_pool` fixture is now both an asyncpg pool and the `PostgresOrm` seam, and `FakeOrm` stands in for the seam where no database is wanted.
The default test tier, with no PostgreSQL running, now covers every line and branch of `infrastructure/engine/repositories/postgres_*`: nine more recorded SQL transcripts and unit tests over scripted fakes, and `PostgresReachability` takes its `connect` call as an argument (#437, #438).
- Tests: an in-memory `PostgresOrm` interprets the Core statements the repositories issue and keeps the mapped schema's keys, defaults and CHECKs, so 102 repository tests also run with no PostgreSQL; what it does not interpret it refuses by name (#437).
- Tests: PostgreSQL's answers to SQL only it can evaluate are recorded at the `PostgresOrm` seam and replayed with no service; the advisory-lock tests use it, and a transcript fails once a migration changes (#438).
Every sovereign surface port has one contract over its in-memory implementation, with its real adapter opted in by `VIBEY_TEST_<SURFACE>_<KEY>`; `InMemoryCache` takes an injected clock (#441).
Tests over the in-memory fakes now take the `application` and `infrastructure` coverage floors to
100% with no PostgreSQL and no broker, and the `cli` floor to all but 28 statements and 8 partial
branches, all in `cli/engine/controllers/main.py`. The default run still selects `integration`
tests and CI still declares the services; #443 records what is left.
The `local` requester has a registered in-memory spawner fake, and its cases also run over the in-memory harness fakes (vibey#459).
The test harness's seams have registered in-memory fakes (lock, run store, tree digest, environment probe, executor, coverage gates and keeper, atomic file) (vibey#459).

`FileTestRunStore.finish` now refuses to rewrite a finished attempt, as #459 and the in-memory store already require.
The ports the loop runners share have in-memory fakes, registered in the port parity registry (#468).
`SandboxTools` takes its shell timeout as a constructor argument (default 120 seconds) instead of a literal.
The managed model servers take declared seams for starting a server, probing and
signalling its process group and picking a port, and their tests no longer patch the
standard library (#476).
- The `qwenloop` command line reads every outside collaborator from `QwenloopComposition`, found on typer's `ctx.obj`, so its tests patch nothing (#477).
vibey-gh's reconcile runs git through an injectable runner, with a scripted fake, so its tests no longer patch subprocess or its own methods (#479).
- The `vibey-gh` merge train, issue automation and fork mirror take their `gh` transport or git runner as arguments, and `Cli.main` takes its services, so their tests patch none of them (#480).
- The `vibey-gh` tests under `tests/infrastructure/gh` and `tests/cli/gh` hold no `monkeypatch.setattr`, `patch` or `Mock`: the commands and classes they exercise take their samplers, openers, transports, git runners and services as arguments, with the real ones as defaults (#481).
Key Vault and App Configuration clients come from injected factories with in-memory fakes, so the two bootstrap repository test modules no longer patch the Azure SDK (#482).
- `ApplicationBootstrap` takes its configuration repository factory and telemetry manager by injection; its tests use in-memory fakes and patch nothing.
- The bootstrap context's Service Bus handler takes its alert function as an argument, and its consumer and dead-letter tests use in-memory receivers, processors and queues instead of mocks (part of #484).
- The log transports take their SDK client, engine and HTTP session factories by injection (production defaults unchanged), and their tests use in-memory fakes instead of patching (part of #484).
- The email, App Configuration and document clients, the tenant credential, the log-flag facade and the lock renewer are injectable too, and the suites that patched them use fakes (part of #484).
- The remaining coverage-fill suites use real failure inputs and declared seams (PDF scrubbing, telemetry, alerting, heartbeat, identity, scaffold, database engine), so tests/infrastructure/bootstrap has no patching outside composition_roots (part of #484).
- An in-memory Service Bus with peek-lock, settlement, delivery counts and clock-driven lock expiry joins the bootstrap test fakes (part of #484).
The codexloop CLI takes its collaborators from a `CodexloopComposition`, and the session lock, the gateway probe and the async bridge take their operating-system and transport calls as arguments, so their tests patch nothing (#485).
`claudeloop run` takes its logging, config, plan parser, runner factory and stream UI from a typer-context composition; its tests patch nothing.
- The remaining `claudeloop` commands (`savepoints`, `unwind`, `speak`, `watch`, `connector list`, `research status`, `response copy`) read their collaborators from the typer-context composition, and `App.main` takes its argument vector, so the claudeloop command tests patch nothing (#487).
- The `claudeloop` agent gateway, capacity probe, session catalog, API gateway, stream UI, snapshot builder, resource adapter and follow commands take their SDK client, resolver, sleeper and file copies as arguments; no `claudeloop` test patches anything (#488).
`ci.yml` smokes `vibey install --check` and `vibey doctor` on Arch Linux and on macOS (sub-doctrine 8.h).
- Proposed ADR-0127 (the thorough ledger, 7.c) and ADR-0128 (always measured, 8.g) (#525).
- Proposed ADR-0129 (the default model, 8.d) and ADR-0130 (Arch Linux and macOS, 8.h) (#526).
- Proposed ADR-0131 (the searchable ledger, 7.a) and ADR-0132 (forward-compatible readers) (#527).
ADR-0039 to ADR-0049 now say accepted, since every sub-doctrine they cite is ratified, and a meta-test keeps an ADR status in step with the canon.
vibey-gh local review and triage ask their model through a declared transport, so another route can be added without touching the request or its schema.
The engine-health repository reads and writes through the ORM seam.
The rotation-cursor repository reads and writes through the ORM seam, with one upsert statement for both writers.
The ledger repository appends and reads through the ORM seam; the stored payloads and digests are unchanged. Database refusals from it now surface as SQLAlchemy `DBAPIError`/`IntegrityError`, with the driver's SQLSTATE on `.orig`.
The job queue's enqueue-side statements exist as SQLAlchemy Core (`JobStatements`), and the job row mapper reads rows from the ORM seam as well as from asyncpg. Nothing executes them yet.
The job queue's claim and settle statements exist as SQLAlchemy Core too, matching the queue's current SQL. Nothing executes them yet.
PostgresJobRepository takes the ORM seam: enqueue, enqueue_batch, list_for_cycle, count_unsettled, queue_depth and get run SQLAlchemy Core statements; claim and settle still use the pool.
- The project repository creates and reads projects through the ORM seam; the phase move and its ledger event stay on asyncpg for now (#598).
The ledger search builds a SQLAlchemy Core `SELECT` and reads through the ORM seam; the criteria, order and truncation flag are unchanged.
The handoff store writes and reads through the ORM seam; the stored row is unchanged.
The human-gate store raises, answers and reads gates through the ORM seam; the answer, its ledger event and the job's release still commit together.
The integration advisory lock is taken and released through the ORM seam, on an autocommit connection held until release.
The test harness and every start's preparation migrate by database URL, on an unpooled engine of the migration's own.
- The schema migrator runs on SQLAlchemy `AsyncConnection`; only the multi-statement migration scripts use the asyncpg driver connection (#604).
A meta test now fails when a surface, engine run, model client, sampler, sink, test
harness or delivery command goes unmeasured (sub-doctrine 8.g, #659).
A test holds the two copies of 8.b's default paid forge, vibey's and vibey-gh's, equal.
- CI requests the root suites from the family's test harness (`vibey test run --fresh`): the test shards, the no-loss suite and the PostgreSQL rows. The harness now passes `CI` and `VIBEY_SHARD` to the run (#736).
The import contracts now keep the ORM and the database drivers (`sqlalchemy`, `sqlmodel`, `alembic`, `asyncpg`, `psycopg`) out of `domain`, `application` and `tui`, declared under `[tool.vibey.layout.persistence]` (#767).
- **Database:** the job-ready LISTEN takes its connection from the family's engine factory, and the one driver-level exemption is written down in the module (#768).
- **Doctor:** the database checks of `vibey doctor` are a `DatabaseCheck` class over the family's engine factory; the verdicts and their wording are unchanged (#769).
`vibey recover` goes through the queue port (`JobRepository.recover_leased` and `count_leased`) instead of opening its own database connection.
asyncpg imports and raw SQL sites are now ratcheted: a new one fails the build, and a removed one must be struck from the list. `vibey up`'s database probe connects through the family's engine factory.
- Proposed ADR-0122: the ledger segment codec, chunk rule, content address and hash walk (#772).
- Proposed ADR-0123: rotating the ledger through its storage tiers without breaking append-only (#773).
- Proposed vibey-gh ADR-0005: fitting the duration dilation phi and emitting the repair gradient (#794).
The fit journal is now a declared class, `FitJournal`, with one writer and one reader of its lines (#796).
- Proposed vibey-gh ADR-0006: rendering the managed workflow set per forge, Forgejo Actions first (#808).
A seeded property test proves, on GitHub, GitLab and Forgejo facts, that a verdict for one head never stands for another (#809).
A meta test holds every tracked `.vibey-gh.toml` to a declared `[platform] kind`.
An adversarial corpus pins what the mutation scope refuses.
- Proposed ADR-0124: starvation, aging and fairness of the job claim order (#830).
- Proposed ADR-0125: anchoring the ledger chain's head outside the database, with its threat model (#831).
A meta test pins the free path: the sovereign opt-in configuration runs local engines only, `claudeloop` is the one paid engine on without a declaration (sub-doctrine 8.b, ADR-0107), the default cloud is OpenStack, and every command answers `--help` with no paid credential (vibey#834).
- Proposed ADR-0126: how a discovery proposal parks as a human gate before any project exists (#835).
- A caller scope tells a surface lane which project, and job, an operation is made for.
- ACP bootstrap tests wait by time rather than by event-loop turns, so a slow thread on a busy runner no longer fails them.
Added `tests/domain/test_adversarial_command_guard.py`: an adversarial corpus stating exactly what the destructive-command guard blocks, allows and over-matches today, with the three known evasions (`git -C … reset --hard`, `rm -r -f /`, `rm -rf $HOME`) pinned as strict xfails. Tests only.
An adversarial test module pins what `PromptShield` catches and strips, and five documented guarantees it does not yet meet (8-bit CSI, C1 controls, the bidi override, two common injection paraphrases) as strict xfails, so a later fix has to flip them deliberately (#827).
**Every versioned component now sits at 0.3.0, pre-1.0** (`claudeloop`, `codexloop`, `vibey-runners-common`, `vibey-gh`, `vibey-bootstrap`, `vibey-skills`, the krypton mobile and web app, the desktop client and `@vibey/core`; `vibey-engine`, `krypton-app`, `qwenloop` and the VS Code extension were already there). This is a renumbering, not a rollback of behaviour: the old numbers (claudeloop 0.8.0, codexloop 0.4.0, vibey-runners-common 0.1.0, vibey-gh 1.73.0, vibey-bootstrap 4.2.3, vibey-skills 2.28.0, app 1.0.0, desktop and core 0.2.0) were never a promise the project has kept, and nothing is published at the new numbers by this change. `tests/meta/test_pre_1_0_versions.py` now reads every one of those declarations, with no exemptions, and fails if any is above the `max_major` cap or disagrees with the constant that exposes it.
The CI-tier meta test that asserted the two VS Code extension checks are required (and read a table the extension's removal deleted) now asserts the opposite: no ruleset requires a retired VS Code job and `ci.yml` carries none. This repairs `develop` after #2011 and #2014 landed together.
The `vibey connect` golden tests now assert the written config names vibey and the listing names every client, so the repo guard that every test asserts something passes.
**No admin bypass on `develop`, and `CI result` is a required check.** `[rulesets.integration]` now declares `bypass_actors = []` and adds the aggregate `CI result` job to `required_checks`, so every change lands through the merge queue and no seat can merge past a red or pending check. `main` keeps its bypass: a promotion is one controlled rebase. Apply with `vibey-gh rulesets` after this merges.
The primary-interface end-to-end test now asserts the ledger phases it reaches and waits through an injected pause instead of a literal real-clock sleep.
The egress gate's listener tests start the gate again on fresh ports when one was taken after
it was chosen, and report how the gate ended instead of only that it never came up.
A meta-test now fails when a new code path answers a gate for a scoped principal without consulting `HubScopePolicy.action_for_gate`, so the spend-gate rule cannot be bypassed by a new entry point.
Sweep of the krypton leftovers after the three clients were retired (ADR-0108): the rolling `krypton-nightly` prerelease is gone from `release-binaries.yml` (its `nightly` job, mode, schedule and dispatch input), from `scripts/release_binaries.{py,toml}` and from the downloads page, so the workflow only attaches the `vibey-engine` wheel and sdist; the generated TypeScript, GTK and C design-token outputs and their emitters are removed; the mock-screenshot generator, its ten images and the gallery guide are removed; the hub's front door now points at `vibey connect`, `vibey mcp` and `vibey acp` instead of the retired apps; and the retired-app statements in the README, the guides, the expansion runbooks and the architecture map are corrected.
A meta test pins every call site that moves a guarded phase edge without `evaluate_transition` (BUILD to REVIEW among them, whose guard is never evaluated in production), so a new bypass fails CI and wiring one removes its entry.
**An end-to-end test drives a whole project through the primary interface** (`tests/system/test_primary_interface_e2e.py`, ADR-0108, issue #1953): one story in plain words, told once to the real `vibey acp` agent and once to the real `vibey mcp` server, against the real hub (`ServeCommand`), PostgreSQL and the full worker with scripted engines. It covers the sentence that starts a project, DESIGN gates answered in the chat, BUILD, a `budget_exhausted` gate the agent refuses and points to `vibey answer`, REVIEW, and DONE, and asserts the agent principal never held `spend`, `bump` or `workflows`.
**Minor release 0.4.0 of every component** (`vibey-engine`, `krypton-app`, `claudeloop`, `codexloop`, `qwenloop`, `vibey-runners-common`, `vibey-gh`, `vibey-bootstrap`, `vibey-skills`, the krypton mobile and web app, the desktop client, `@vibey/core` and the VS Code extension). It is 0.4.0 and not the staged 0.3.1 because the version rule (`[version] content_paths`) makes any change to packaged source a minor, so `vibey-gh promote` had already raised the staged 0.3.1 to 0.4.0; the bump is now staged deliberately at 0.4.0. Open VSX refused to republish the extension's removed 0.3.0, so the extension ships as 0.4.0. The engine adapter's `run --help` probe timeout is now configurable (`help_timeout`, default 30 s; #1907). Staged only: the managed workflows stay pinned to `vibey-engine==0.3.0` (`[install] pin = "0.3.0"`) until 0.4.0 is published.
Declare the ruleset bypass list as code: organization admin, repository admin, maintain and write on both the `develop` and `main` rulesets in `.vibey-gh.toml`, so `vibey-gh rulesets` keeps it instead of erasing a list set by hand in the settings page. Applying it stays a deliberate `uv run vibey-gh rulesets`.
The `develop` and release rulesets (`.vibey-gh.toml [rulesets.integration]` and `[rulesets.release]`) no longer require `VS Code extension (ubuntu-latest)` and `VS Code extension (macos-latest)`, ahead of the extension's removal (ADR-0108). A required check that no job produces would block every merge, so this lands first. The rendered `automation-bootstrap.yml` and the contributor docs follow. The ruleset reaches GitHub through `vibey-gh rulesets`, which runs after a successful `Release` on `develop`.
Reworded the text that still presented the retired krypton clients (ADR-0108) as something a reader can use today: the hub's OpenAPI summary and `vibey serve` help (`docs/reference/hub-api.json` regenerated), the hub, ACP and workflow docstrings and comments, the host-health page, the hub API reference, SECURITY.md, the install, Kubernetes, outcomes and demo guides, the `vibey-chat-driver` skill in every agent tree, and the `--with-krypton` install line in the outcomes index. They now name `vibey mcp`, `vibey acp` and the hub's other clients. ADRs, the changelog, plans, evidence, design assets and the uninstall script are unchanged.
**ruff and `mypy --strict` now cover `scripts/` and the storm tools, and a census covers every tracked Python file** (`pyproject.toml`, `scripts/static_gates.py`). CI runs the extra trees from `[[tool.vibey.static_gates]]` as Gate 3b, and `tests/meta/test_every_python_file_is_gated.py` fails on a tracked Python file that is outside either gate without a recorded reason.
A PostgreSQL test reads a ledger from sealed segments plus its raw tail and holds it equal to the untiered ledger, including the no-loss gate's R6 range digest; a lost segment raises an R6 violation (vibey#1518).
**The managed workflows pin `vibey-engine==0.4.0`.** The transitional `[install] pin = "0.3.0"` is gone now that 0.4.0 is on PyPI, so the pin is derived from `[project] version` again and the workflows are re-rendered.

## [0.8.0] (2026-09-16)

### Features

* **ci:** `develop` admits changes through a declared merge queue, and CI answers `merge_group` events so the queue can see its own checks. A pull request whose checks passed against an older base proves only that combination was green; nothing between that base and `develop`'s tip was ever built with it, and `strict_required_status_checks_policy` buys that proof by hand, one rebase at a time, with the base moving underneath. The queue is declared in `.vibey-gh.toml` rather than clicked, so it can be reviewed and restored like any other branch rule, and it is off by default for everyone else ([ADR-0036](docs/architecture/decisions/0036-the-merge-queue-is-declared-not-clicked.md))

### Bug Fixes

* **worker:** every composed worker logs through the structured logger, so a sensitive field is still redactable. `application.observability.StandardLibraryLogger` renders fields into the message as `key=value` before any sink sees them, and `configure_logging` redacts by **field name** — so a value sensitive only because of its key survives flattening (`{'event': 'job.deferred password=hunter2'}` passes through untouched, where `{'event': 'job.deferred', 'password': 'hunter2'}` becomes `[REDACTED]`). That logger exists as a last resort because `application/` may not import `infrastructure/`, and its own docstring says a composition root should inject the real one — but all three `WorkerLoop` builders in `bootstrap.py` constructed it without a logger, making the flattening default the production path for every worker, including the defer line that logs `reason=outcome.detail`, free text a handler controls. `bootstrap` now injects `StructlogAppLogger`, a test asserts every construction keeps doing so (verified to fail when one injection is removed), and the limitation is recorded at the default's definition rather than left to be rediscovered
* **cli:** releasing the SIGTERM latch no longer destroys the worker's drain handler. `cli/main.py` installs the drain handler with `asyncio.add_signal_handler(SIGTERM, ...)` and then calls `SIGTERM_LATCH.release()`, which ran an unconditional `signal.signal(SIGTERM, SIG_DFL)` — overwriting the handler installed twelve lines earlier, so a worker pod sent SIGTERM died where it stood instead of draining: exactly the Kubernetes scale-in failure the latch exists to make survivable, caused by the line meant to clean up after it. The docstring carried the premise that hid it — *"the real handler replaces this one"* — when the ordering is the reverse. `release()` now restores the default only while the latch's own handler is still installed, compared against the object `arm()` actually handed to `signal.signal`; an identity check against `self._remember` cannot work, because a bound method is rebuilt on every attribute access. It read as a flake because `arm()` runs once per process at import, so in a full suite whichever worker test ran first spent the latch and `release()` became a no-op for every later one — `test_worker_drains_on_sigterm_rather_than_claiming_more` failed only in isolation or when xdist scheduled it first, and then as `worker 'gw0' crashed` rather than an assertion, because SIG_DFL terminates ([ADR-0026](docs/architecture/decisions/0026-tini-pid1-and-the-sigterm-latch.md))
* **worker:** a deferring worker says why -- one `job.deferred` log line per deferral naming the job kind, the work item, the reason and the retry time, so a job that can never make progress no longer looks like an idle worker. The line is written after the queue transition, never before: a worker whose lease expired mid-handler has deferred nothing, and it says `job.defer_rejected` at warning instead of claiming a `retry_at` the job never took
* **ci:** a commit made in the GitHub web UI is checked on push, not at merge. The pre-commit hook enforces the Conventional subject and the `Made-With:` trailer, but a web-UI commit never runs a hook, so those landed unchecked and only `Provenance` caught them — at merge time, when a history rewrite and a force-push were the only remedy. Four commits across #171–#174 arrived that way in a single day. The `Conventional Commits` workflow now runs on every pull request push and normalises a nonconforming subject while the branch is still the author's own; it refuses to rewrite a branch carrying merge commits and fails loudly there instead, because an automatic rewrite of somebody's merge is not a tidy-up. `"Conventional Commits"` joins `[pr_automation] scan_workflows` in the same change: that list renders into `pr-automation.yml`'s `workflow_run` trigger, and a gating workflow missing from it completes without announcing anything, which is how a pull request ends up blocked with every check green and nothing to rerun
* **worker:** a job that burns its last attempt parks on an `attempts_exhausted` human gate carrying the grant to type, instead of dying as a `failed` row nobody was told about; answering `--raw '{"max_attempts": N}'` widens the bound on the job row so the granted retries survive the next nack (ADR-0024)
* **gh:** the exported book opens: chapter markup is rewritten as well-formed XHTML with
  mkdocs' `&para;` permalinks and other named entities resolved, site chrome dropped, and
  SVG's camelCase names preserved — what counts as chrome and which names are
  case-sensitive are constructor arguments, not policy ([#162](https://github.com/the-vibey-project/vibey/issues/162))
* **worker:** `vibey worker --engines <list>` that matches none of the worker's engines — `--engines qwenloop` without `VIBEY_FEATURE_QWENLOOP`, say — is refused at startup with the reason and the switch that fixes it, instead of starting a worker with no engine adapters that deferred every engine-driven job forever, silently. With the feature on, `qwenloop` now joins the startup preflight sweep, so its conformance warning appears like every other engine's.
* **codexloop:** adopt the OpenAI SDK 3.14.1 surface deliberately, and bound the dependency so it cannot drift again. `openai>=1.40` had no upper bound, so CI installed 3.14.1 while `api_baseline.json` was frozen at 3.0.0's 320 methods; the drift gate fired correctly on 374 and turned every open pull request in the repository red over 54 endpoints nobody here had touched. The floor was also already a fiction — an install at 1.40 could never have matched a 3.0.0 baseline. The dependency is now PINNED at `==3.14.1`, not merely bounded: the gate compares the exact method set and OpenAI adds endpoints within a major — 3.11.0 to 3.14.1 added 54 — so a range only moves the next unplanned breakage a few releases out. The pin and the baseline are one fact in two files and advance together. The added surface is purely additive (43 `beta.agents.*`, 10 `live.*`, 1 `safety.alerts.*`; nothing removed, local helpers unchanged), so no `codexloop api` command disappears. `tools/refresh_api_baseline.py` replaces the `pytest --update-baseline` flag the skills documented and which never existed: it prints the delta, refuses a no-op, and is named on all four agent surfaces
* **build:** a one-engine pool (`vibey work --engines qwenloop`) can verify its own work instead of stalling BUILD forever. The `build.verify` independence rule excluded the implementer unconditionally, so a single-engine pool had nothing eligible left, `NoEligibleEngine` became a capacity defer, and the job retried with no park and nothing in the ledger. The exclusion is now waived only when honoring it would leave the configured pool with no reviewer at all, and the waiver is written to the ledger as a decision and to the job result as `independent_review: false` — a non-independent diff review is allowed there, never hidden. With two or more usable engines the rule is unchanged. The waiver decision is written only once the item really passed verification — the ledger is append-only, so a failing gate must not leave behind an entry saying the item was verified — and `verify.require_independent_review = true` in the project config restores the strict rule for projects that would rather stall than accept a self-review ([ADR-0035](docs/architecture/decisions/0035-independence-is-the-default-not-an-absolute.md)).
* **design:** the ledger names the engine that actually did the DESIGN work. `design.interview` and
  `design.research` events were attributed to claudeloop whatever `--provider` was in force, so a
  sovereign run on qwenloop -- and a scripted run with no engine at all -- wrote a false actor into
  an append-only record. Each `DesignProvider` now declares its own `engine_id` (`None` for the
  scripted one) and the composition root reads it; the `design.synthesize` exclusion follows the
  same derived value ([#115](https://github.com/the-vibey-project/vibey/issues/115))
* **ledger:** every phase move now writes the `PhaseTransitioned` event the ledger always declared,
  in the same transaction as the compare-and-set that moves the phase — so a project's path through
  the six phases is reconstructable from its own history, and no move can commit without its event

### Features

* one correlation id per delivery: every ledger event of a project's DESIGN, BUILD and REVIEW phases now carries the same `correlation_id`, derived from the project alone so a REVIEW loop-back does not mint a second one, instead of a fresh `uuid4()` per write site. Per-run identity moves to the `causation_id` column, which already existed and was always empty, so individual engine runs stay distinguishable. The id is also bindable into the structured log context under a configurable key ([#89](https://github.com/the-vibey-project/vibey/issues/89))
* **cli:** `vibey recover` reports how many jobs it actually put back — the status-string pattern carried a doubled backslash, so the count was always `0`
* **cli:** the next-step hints after `EscalationExhausted`, `HandoffRejected` and `BudgetExceeded` name commands that exist — they pointed at a `vibey gates` command that has never existed, and at a `[budget]` table nothing reads
* **review:** REVIEW no longer runs a hard-coded security scan. `bandit -q -r src` walked the
  absorbed workspace members and failed every cycle, looping REVIEW back into BUILD forever; no
  narrower path is right for anyone else either, because `bandit` exits 0 on a path that does not
  exist, so a baked-in default would report a passing security check that examined zero files.
  Both the security and code-review command lists are now project configuration
  (`review.security_commands`, `review.code_review_commands`), and `security_commands` defaults to
  empty — a project that wants the check configures it
### Documentation
* stop tracking the two built documentation sites (`site/` and `src/vibey_tools/gh/site/`): 5.8 MB of stale rendered HTML — a second, drifting copy of the docs, the ADRs and the runbooks — that `properdocs build` regenerates and that CI never reads ([#155](https://github.com/the-vibey-project/vibey/issues/155))

* **rotation:** an engine that ran out of credits is probed again once its backoff elapses, instead of being excluded for the rest of the project until someone edited `engine_health` by hand; the selector now half-opens on `probe_next_at` as well as `resets_at`. An engine opened by `AuthenticationFailed` still gets no clock-based probe -- waiting cannot fix a credential -- but a preflight whose auth succeeds half-opens it, so re-authenticating is enough to bring it back.

## [0.7.0] (2026-09-15)

### Features

* **gh:** the book and the research paper linked from every page's navigation and footer, the channel chooser and `llms.txt`, and attached to each GitHub Release; this repository adopts `github-release.yml` ([#147](https://github.com/the-vibey-project/vibey/issues/147)) ([c696374a](https://github.com/the-vibey-project/vibey/commit/c696374a51a2c08f82d7c53f1f1fe1ecda55b22b))
* absorb vibey-gh, vibey-skills and vibey-bootstrap into `src/vibey_tools/` with history preserved ([#140](https://github.com/the-vibey-project/vibey/issues/140)) ([ef52670b](https://github.com/the-vibey-project/vibey/commit/ef52670b3da873e471806596dc7e9c5b92f89ef5)) — imports [ce6c2cce](https://github.com/the-vibey-project/vibey/commit/ce6c2cce571c7fc29c90a25d7bff56e52b9bab1c) (vibey-gh), [bc424175](https://github.com/the-vibey-project/vibey/commit/bc42417511a52d0c35af26808656ba25c5649a18) (vibey-skills), [b49108d5](https://github.com/the-vibey-project/vibey/commit/b49108d534946b7fd7c7d81303013514f0ddbdff) (vibey-bootstrap)
* **workspace:** register `src/vibey_tools/*` as uv workspace members and resolve the tools from the tree ([4e55a60e](https://github.com/the-vibey-project/vibey/commit/4e55a60e9007c6b98f6f05777d838d9b0eac2d7c))
* **build:** let the image build vibey-skills from the tree, and stop shipping the subtrees ([8cbdb7b4](https://github.com/the-vibey-project/vibey/commit/8cbdb7b44bbc96e9918dfd8bd8d40f768da8c22e))

* **gh:** governance published on every docs page and in the book; LaTeX rendered on the site from a self-served, checksum-verified MathJax ([#158](https://github.com/the-vibey-project/vibey/issues/158)) ([df68a084](https://github.com/the-vibey-project/vibey/commit/df68a084d1c33a730268f4e947c5d76d7b0dd1d8))
### Bug Fixes

* **gh:** review, repair and conflict jobs load plugins from a configured marketplace (this repository's own `src/vibey_tools/skills`) instead of a deleted repository ([#149](https://github.com/the-vibey-project/vibey/issues/149)) ([7a5b3b9c](https://github.com/the-vibey-project/vibey/commit/7a5b3b9c4c4631023020668b1e62e7bec61e68f4))
* **gh:** a manual GitHub Release must prove its commit is on the release branch with a successful release run, and never executes the target's code ([#147](https://github.com/the-vibey-project/vibey/issues/147)) ([98f1c81b](https://github.com/the-vibey-project/vibey/commit/98f1c81b3d076164c04c1f420bddb8aa7dab81ed))
* **gh:** list the print HTML book in `llms.txt` ([#147](https://github.com/the-vibey-project/vibey/issues/147)) ([683e48d8](https://github.com/the-vibey-project/vibey/commit/683e48d869331993f3c4bc888a5e322df326c85b))
* **worker:** register the SIGTERM handler before any I/O ([2e8e48ad](https://github.com/the-vibey-project/vibey/commit/2e8e48adc39a9c14741e906dd8a6a6e99fc228d2))
* **worker:** a SIGTERM that arrives during startup is no longer thrown away ([44c1c21a](https://github.com/the-vibey-project/vibey/commit/44c1c21a3924ed3275eb0d5fb83f69c442515364))
* **deploy:** tini is PID 1, because a Python process cannot win this race ([5ab84605](https://github.com/the-vibey-project/vibey/commit/5ab84605269a2d621df7e90abf81b7e3727d6ebe))
* **security:** the tooling is a declared path, never a search — and gate the absorbed suites ([7be8227d](https://github.com/the-vibey-project/vibey/commit/7be8227db595375312ab402d4a61e55a728b5a4e))
* **build:** my own .dockerignore excluded a package, and add the guard that catches it ([64ca4562](https://github.com/the-vibey-project/vibey/commit/64ca4562c849108cd0e1d3ad692a086bc45881df))
* ship the `vibey_bootstrap.gh` compatibility shim, and settle on one formatter ([8d468d1d](https://github.com/the-vibey-project/vibey/commit/8d468d1d99b059b850c5c895ea9fe8879ede71e7))
* regenerate uv.lock for the v0.6.0 version bump ([711181ae](https://github.com/the-vibey-project/vibey/commit/711181ae30cfcfd6a9ea634b86607a96cb852625))

* **release:** install uv where the version is stamped, so develop and promotions publish ([#160](https://github.com/the-vibey-project/vibey/issues/160)) ([2f2185a4](https://github.com/the-vibey-project/vibey/commit/2f2185a49290e220ece4135442e47842c6db49be))
### Documentation

* ADR-0016 — code lives in classes, and every class has an interface beside it ([3468bb51](https://github.com/the-vibey-project/vibey/commit/3468bb51944d7840d266a1150846bb587040edc6))
* ADR-0017 — if the family already does it, the family does it here ([15959d87](https://github.com/the-vibey-project/vibey/commit/15959d87dd750c9e2fc4e31d16bc1dc447332bef))
* ADR-0018 — if it can be declared in the repository, it is declared there ([9a819524](https://github.com/the-vibey-project/vibey/commit/9a819524d0bd5f0534038dfb1c82da3c019d1990))
* ADR-0019 — vibey is installable wherever its users already are ([#141](https://github.com/the-vibey-project/vibey/issues/141)) ([16d9adad](https://github.com/the-vibey-project/vibey/commit/16d9adad2ed506d840340820e03c2c6de072d292))
* ADR-0020 — a governing rule belongs in the canon, ratified, or it is not a rule ([#142](https://github.com/the-vibey-project/vibey/issues/142)) ([718e8980](https://github.com/the-vibey-project/vibey/commit/718e8980da52092ce019bd11f59e8bb1da1cf6ab))
* file 12.b, because ADR-0020 was exempting itself from its own rule ([573804b7](https://github.com/the-vibey-project/vibey/commit/573804b790afc646dcd6587421f2bfa275b06498))

* build out every ADR: 0015 rebuilt, 0021–0033 recorded, 0001–0020 brought up to the code ([#159](https://github.com/the-vibey-project/vibey/issues/159)) ([7cf33920](https://github.com/the-vibey-project/vibey/commit/7cf339201597969facd0137fc66f2da30413d2e9))
* the book and the paper everywhere a reader looks; changelog, contributor docs and paper brought up to date ([#156](https://github.com/the-vibey-project/vibey/issues/156)) ([04766b44](https://github.com/the-vibey-project/vibey/commit/04766b4473dc21100a779497c1be3fc400dfc7b1))
* **canon:** sub-doctrines 9.b, 10.e, 12.c, 2.b and 7.b ratified; 12.b cites Article II.3 ([#150](https://github.com/the-vibey-project/vibey/issues/150)) ([b8038420](https://github.com/the-vibey-project/vibey/commit/b80384202adb61b8b92ae455080b7fb7a46c0f00)) ([#151](https://github.com/the-vibey-project/vibey/issues/151)) ([fbc4de65](https://github.com/the-vibey-project/vibey/commit/fbc4de655d9a53204d3940ce9dbcbc83fa697382)) ([#152](https://github.com/the-vibey-project/vibey/issues/152)) ([5a35d9ac](https://github.com/the-vibey-project/vibey/commit/5a35d9aca5a7321951a751b80bedf05a3f1cd348)) ([#153](https://github.com/the-vibey-project/vibey/issues/153)) ([3be10eb6](https://github.com/the-vibey-project/vibey/commit/3be10eb63f2ea77e4a7925624015a2b1a3d2204f)) ([#154](https://github.com/the-vibey-project/vibey/issues/154)) ([2bab0f9f](https://github.com/the-vibey-project/vibey/commit/2bab0f9f37c554c04e7f9d10343e573c760ad1a6)) ([#157](https://github.com/the-vibey-project/vibey/issues/157)) ([061adf5d](https://github.com/the-vibey-project/vibey/commit/061adf5dfb97e7951476be0a9d040a88bbe3224f))
### Miscellaneous Chores

* repoint provenance and every family URL at the-vibey-project ([8ac15815](https://github.com/the-vibey-project/vibey/commit/8ac15815a7a47042cd6872cc6fe3d84a5eb2b043)); repo_name and vibey-skills marketplace instructions updated to match ([1d38ff12](https://github.com/the-vibey-project/vibey/commit/1d38ff1238666e38e56ee75f425aa3469986037e) and siblings)
* **deps:** bump astral-sh/setup-uv from 3 to 7 ([#129](https://github.com/the-vibey-project/vibey/issues/129)) ([0b406f46](https://github.com/the-vibey-project/vibey/commit/0b406f46b44addbb061428c99a400e5fb66ca898))
* **deps:** bump azure/setup-helm from 4 to 5 ([#128](https://github.com/the-vibey-project/vibey/issues/128)) ([1f23cd52](https://github.com/the-vibey-project/vibey/commit/1f23cd52a0cfceb2e2076eb39b52ce19ce255702))
* **deps:** bump docker/build-push-action from 6 to 7 ([#127](https://github.com/the-vibey-project/vibey/issues/127)) ([ad23bce0](https://github.com/the-vibey-project/vibey/commit/ad23bce03a84cb10e578abfa91b5a3dcc1345cce))
* **deps:** bump docker/setup-buildx-action from 3 to 4 ([#126](https://github.com/the-vibey-project/vibey/issues/126)) ([2c532632](https://github.com/the-vibey-project/vibey/commit/2c5326321f3c0b107ef66064f17165ab16162414))
* **deps:** bump docker/setup-qemu-action from 3 to 4 ([#125](https://github.com/the-vibey-project/vibey/issues/125)) ([cff3eed0](https://github.com/the-vibey-project/vibey/commit/cff3eed0d6f5a1bbe6ab64e0669df8914e040f2e))
* develop -> main ([#130](https://github.com/the-vibey-project/vibey/issues/130)) ([23c7c301](https://github.com/the-vibey-project/vibey/commit/23c7c30130358b852f141fe17c231193855dff9b)), reverted by [#131](https://github.com/the-vibey-project/vibey/issues/131) ([b2093525](https://github.com/the-vibey-project/vibey/commit/b20935255aae6792df5905a4b5fed2242ffa57c6))

## [0.6.0] (2026-09-14)

Published to PyPI 2026-09-15 from the promotion PR [#124](https://github.com/the-vibey-project/vibey/issues/124) ([8c3f3a62](https://github.com/the-vibey-project/vibey/commit/8c3f3a62eea76bda175866d7fee20173f6391655)).

### Features

* **runners:** import claudeloop, codexloop, cursorloop, agyloop and qwenloop into `src/vibey_runners/*` with history preserved ([#123](https://github.com/the-vibey-project/vibey/issues/123)) ([cc7e4c02](https://github.com/the-vibey-project/vibey/commit/cc7e4c021735c826d1af7d85f3f7eae822712f23))
* **runners:** add the shared `vibey_runners.common` application package ([1cd11ab8](https://github.com/the-vibey-project/vibey/commit/1cd11ab850f6056c128a98d042ede47661617e18))
* **workspace:** register `src/vibey_runners/*` as a uv workspace at the root ([fa6fd69b](https://github.com/the-vibey-project/vibey/commit/fa6fd69b9b219402e5aa702d77065e9e413f7423))

### Bug Fixes

* **ci:** disable BuildKit for the minikube image build ([233774c0](https://github.com/the-vibey-project/vibey/commit/233774c0ea1e367b1656ff5236a7e84439fba12f))
* **ci:** capture the SIGTERM-test pod's own logs before it's replaced ([14cf1702](https://github.com/the-vibey-project/vibey/commit/14cf1702172df77ccc59fafa2c149356e2b4c269))
* regenerate uv.lock for the v0.5.0 version bump ([829d7b50](https://github.com/the-vibey-project/vibey/commit/829d7b506875977f3947158837ae4c1c642c9265))

### Miscellaneous Chores

* **claude:** move cross-runner interfaces to `vibey_runners.common` ([bae04b7e](https://github.com/the-vibey-project/vibey/commit/bae04b7ec08c3594b331541b51cc105a91b91817))
* **codex:** rewire codexloop onto the shared common interfaces ([f2ebca3f](https://github.com/the-vibey-project/vibey/commit/f2ebca3f9c52dcff05ca9ed307b5355edfa46d8c))
* update vibey-gh workflow templates and fingerprint headers ([0e11464b](https://github.com/the-vibey-project/vibey/commit/0e11464b257c6c3a2ce97224c48401e6a17ba693))
* instrument the worker drain loop to find where SIGTERM stalls ([ac3b2f9d](https://github.com/the-vibey-project/vibey/commit/ac3b2f9d47d411ac361d56392fd4ffaed3f1c4f5))

## [0.5.0] (2026-08-31)

Published to PyPI 2026-09-14 from the promotion PR [#122](https://github.com/the-vibey-project/vibey/issues/122) ([b8cf03ed](https://github.com/the-vibey-project/vibey/commit/b8cf03ed4ce3f4181767b0ce10fa2b44b8a25431)).

### Features

* **design:** a sovereign DESIGN provider — phase one without paid credits ([#120](https://github.com/the-vibey-project/vibey/issues/120)) ([6f86ec1e](https://github.com/the-vibey-project/vibey/commit/6f86ec1e6247bd38f7bcbf02b2761b92dccca51c))

### Bug Fixes

* regenerate uv.lock for the 0.4.0 bump ([#119](https://github.com/the-vibey-project/vibey/issues/119)) ([2eaea251](https://github.com/the-vibey-project/vibey/commit/2eaea2517b6a3878d71dbb6b76612efb423c06f8))

## [0.4.0] (2026-08-31)

### Bug Fixes

* **doctor:** show the sovereign engine ([#117](https://github.com/the-vibey-project/vibey/issues/117)) ([137bba2c](https://github.com/the-vibey-project/vibey/commit/137bba2c1e5b1dc904a73dad0e699dc013627fb8))
* **docs:** repair the five links that abort the channel-site strict build ([#108](https://github.com/the-vibey-project/vibey/issues/108)) ([dd23c762](https://github.com/the-vibey-project/vibey/commit/dd23c762fbe1d7c9253b36a270b0da44ce359241))
* repair PR #96 ([4a4f8c12](https://github.com/the-vibey-project/vibey/commit/4a4f8c12230d82947fee083f97fdb4cc38d44af1), [ec4a9c5b](https://github.com/the-vibey-project/vibey/commit/ec4a9c5bcc00d28e4ba7ec1b7100593fca2ecd13))

### Documentation

* the research paper — ledger-mediated orchestration ([#101](https://github.com/the-vibey-project/vibey/issues/101)) ([352d9cbf](https://github.com/the-vibey-project/vibey/commit/352d9cbf7cd7b7738e8f1a1ad89f557463cecf27))
* BLUF opening and legible phase numbering ([#99](https://github.com/the-vibey-project/vibey/issues/99)) ([59016e52](https://github.com/the-vibey-project/vibey/commit/59016e52189d6ef6ad79334e32e7aadf63513e86))
* embed standing subdoctrine SD-01 — counterparties, trust, and verification ([#110](https://github.com/the-vibey-project/vibey/issues/110)) ([b4614ba3](https://github.com/the-vibey-project/vibey/commit/b4614ba30676442d2ac582e51e050f671832e8da))

### Miscellaneous Chores

* pin vibey-gh 1.50.0 ([#102](https://github.com/the-vibey-project/vibey/issues/102)) ([f1068f85](https://github.com/the-vibey-project/vibey/commit/f1068f85e84391c07bc0f025ffd3f2dae51ae30a))
* pin vibey-gh 1.56.0 ([#103](https://github.com/the-vibey-project/vibey/issues/103)) ([5f3c4eb3](https://github.com/the-vibey-project/vibey/commit/5f3c4eb3f849c8b4d8ca48e7ae4aae2667567daa))
* render the managed workflows with the real 1.56.0 tool ([#105](https://github.com/the-vibey-project/vibey/issues/105)) ([5ee93b7a](https://github.com/the-vibey-project/vibey/commit/5ee93b7a0c0d6615a57a6cebae73abc267d5c6b2))
* pin vibey-gh 1.58.0 ([#112](https://github.com/the-vibey-project/vibey/issues/112)) ([af596f78](https://github.com/the-vibey-project/vibey/commit/af596f78043257660bd1973051b0d9392ff08012))

## [0.3.0] (2026-08-29)

### Bug Fixes

* replace the git source pin so the package can publish at all ([#92](https://github.com/the-vibey-project/vibey/issues/92)) ([643e78e4](https://github.com/the-vibey-project/vibey/commit/643e78e4da62b595f71aaf17f72e30ea5863629f))
* publish the TestPyPI rehearsal as vibey-dev ([#93](https://github.com/the-vibey-project/vibey/issues/93)) ([a9acd42a](https://github.com/the-vibey-project/vibey/commit/a9acd42af81bd33ddd590919dba28db6ff3d6c42))

### Miscellaneous Chores

* adopt vibey-gh 1.39.0 — provenance, gated automation, ProperDocs ([#91](https://github.com/the-vibey-project/vibey/issues/91)) ([80264c2b](https://github.com/the-vibey-project/vibey/commit/80264c2be624e58060fa1f263759df634a194ef8))
* migrate the provenance URL to vibewithadam.matthewsteinberger.com ([#95](https://github.com/the-vibey-project/vibey/issues/95)) ([49c94d06](https://github.com/the-vibey-project/vibey/commit/49c94d06064808f3324dad7abf3b85fe6cfab921))
* pin vibey-gh 1.47.0 ([#100](https://github.com/the-vibey-project/vibey/issues/100)) ([1a96df91](https://github.com/the-vibey-project/vibey/commit/1a96df918388c99379d9d1418c037ecc851f297f))

### From 4.6.0 (2026-11-05)

#### Features

* **The mobile and web app can start and steer a project, answer the design interview, and notify you:** a Start screen
  (name and a sentence of intake; the host chooses the folder), Resume, Pause and Unwind on each project card (Unwind
  shows what it would cancel first, asks for a reason, and re-checks it is you with Face ID, Touch ID or the passcode),
  and an "Accept the suggested answers" button for the design interview, which used to say "answer this on the host".
  The app now uses `expo-notifications`: while it is open or just in the background it tells you when a project needs
  you, when a spending question appears, and when a project finishes, honoring the switches in Settings. A closed app
  hears nothing yet: that needs the hub to push.
* **`vibey --help` is now a map, not a wall:** the thirty-four top-level commands are grouped into six panels in the
  order a newcomer needs them (Start here, Decisions that are yours, Watch and steer, Run the machinery, Maintain,
  Tools for agents), each with a one-line summary, and the help ends with four commands to copy. Every command's own
  `--help` keeps its full text. A command added without a place in the list now fails a test.
* **krypton desktop starts, pauses and unwinds projects, and has an app menu, an About dialog and a tray item:** the
  same four hub routes the phone and the VS Code extension use (ADR-0091), a dry run before any unwind, and a tray
  (menu bar on macOS, StatusNotifierItem elsewhere) that shows waiting gates and lets the window close to it. The
  Linux tray is compile-checked, not run against a bus.
* **A developer-experience reference now ships in vibey-skills:** the new `developer-experience` plugin holds the
  Developer Experience Blueprint as five skills (principles and feedback loops, CLI and error messages, API/SDK and
  documentation, interfaces/onboarding/agents, and the measurement checklist with the weak-evidence register), every
  rule keeping its A/B/C evidence grade. The catalogue is now 148 plugins and 799 skills.
* **vibey-skills now carries Part 2 of the Developer Experience Blueprint:** the `developer-experience` plugin grows from
  five skills to nine, adding the eight placement rules and feature-to-surface matrix, VS Code and desktop surfaces,
  iOS/Android/web surfaces, and the non-developer ladder with visual design and accessibility. Part 1 is unchanged and
  the weak-evidence register and sources now include Part 2's unverified claims. The catalogue is 803 skills.
* **Fedora support:** `vibey install` now recognises Fedora (and `ID_LIKE=fedora` derivatives) and
  installs the local stack with `dnf` — PostgreSQL (`postgresql-server`) and Ollama — and the CI
  `desktop` job builds and tests krypton desktop on `fedora:latest`. An RPM spec for the desktop
  app is declared in `clients/desktop/packaging/fedora/`, to be published to a Fedora COPR on the
  operator's word (ADR-0019). Contributed by @montionugera (#1645, closes #1188).
* **The hub has a front door:** `krypton` opens `http://127.0.0.1:8765/` in a browser, and that address answered
  `{"detail":"Not Found"}`. `GET /` now returns a plain page that says the hub is running and where to go next
  (the desktop app, `@krypton /new` in VS Code, `vibey hub pair` for a phone, `vibey new` in a terminal). It holds
  no data, asks for no credential, has no script and sits outside the API contract; its Content-Security-Policy
  admits its one style block by hash, and every other route keeps `default-src 'none'`.
* **A paired phone or desktop app can start, pause, resume and unwind a project:** four hub routes
  (`POST /api/v1/projects`, `.../work/start`, `.../work/pause`, `.../abandon`) need the existing `run` scope and run
  the audited CLI commands on the host (ADR-0091). A device sends a name and a sentence of intake, never a path:
  the folder is `<[hub] projects_root>/<name>`, and `projects_root` is unset by default, so nothing can be started
  from a device until the host says where. Unwinding shows a dry run first and records the reason on the ledger.
* **Pause, recover and retry one project without touching the others:** `vibey recover --project ID --stop-workers`
  and `vibey retry ID` now stop only that project's workers (`vibey worker --project ID`) instead of every worker
  this user runs. A worker that serves every project is left running and named; because it may hold one of the
  project's leases, `recover` then resets none and exits 1 until you add `--include-shared`, so a job is never run
  twice. `--all` still stops them all.
* **The chat now narrates a running project:** after `/new`, `/reply` or `/resume`, krypton follows the project and tells
  you each phase it enters, any job that fails, when no worker is running it, and the moment it needs you or is done,
  so a conversation drives a project to completion. `/follow` watches again; `vibey.followPollSeconds` and
  `vibey.followMinutes` tune it. `/pause` now stops only that project's worker, and the commands work over a paired hub.
* **krypton can start and drive a whole vibey project from the editor:** `@krypton /new`, `/next`, `/reply`,
  `/pause`, `/resume` and `/unwind` (and a Projects view with a Start button, a right-click menu and a new
  walkthrough step) take a project from an idea through its design questions to a build, and unwind it on
  command after showing what would be cancelled. `vibey new` gains `--json` so a client no longer scrapes text.
* **CLAUDE.md, AGENTS.md and GEMINI.md are generated from one source:** `docs/agents/instructions.toml` holds a `full` edition of every block (CLAUDE.md and AGENTS.md) and a `brief` one (GEMINI.md, a condensed statement of the same rule), with every difference between the three doors declared beside the text, and `python scripts/agent_instructions.py render` writes them. `check` (run by `tests/meta/test_agent_instructions.py`) fails, naming the command, when one was edited by hand or not regenerated. The block between `<!-- vibey:begin -->` and `<!-- vibey:end -->` is the provisioner's and is carried over from each file untouched. The divergences the files had are resolved deliberately, not by overwrite: **AGENTS.md cited Article IV.4 and CLAUDE.md Article II.3 for the same governing-rule bullet; the operator ruled II.3 is correct**, so AGENTS.md now cites II.3. AGENTS.md's wording had also fallen behind CLAUDE.md's (the `tools` matrix on Python 3.12, 3.13 and 3.14, the PostgreSQL line, the maintenance note), so CLAUDE.md's text is the one carried. AGENTS.md alone carried the "Sovereign self-hosted free is the only default" non-negotiable (sub-doctrine 8.b, ADR-0042), a ratified rule that binds every agent, so it is now in all three, with a new brief edition for GEMINI.md. GEMINI.md also gains the foreground-git rule (new brief text), moves "capacity rejection outranks a completion claim" next to the other core rules, and puts Phases where CLAUDE.md has it. SD-01 stays in CLAUDE.md alone, declared as such: whether AGENTS.md and GEMINI.md must carry it too (SD-01 §8) is a governance question left for the operator. The three files gain a one-line comment saying they are generated. The ADR count, repeated in all three, now has one place to be bumped. Closes #1688.
**The krypton app now has a test that fails when a control has no accessible name** (#1698, part of #1665; the first of that issue's slices). `test/ui/accessibility.test.tsx` renders every screen with data that makes it show its controls and reads the tree for what a screen reader would meet: every pressable, text input and switch must have a name and every pressable a role, and a screen that shows fewer controls than it should fails too. The checker is itself tested on deliberately broken trees, and removing a switch's label makes the suite fail. Two real gaps are fixed: a loading spinner now says "Loading", and the tab bar's glyphs are hidden from the screen reader so each tab is read once, by its title. The screens already named their controls; this makes it stay true. **Not done:** nobody has walked the app with VoiceOver or TalkBack (rows marked "not run" in the new `clients/app/ACCESSIBILITY.md`), and the notification actions, Share, App Shortcut and widget of #1698 are separate slices.
* **The phone app says what to do when the hub is not running, and reconnects by itself (#1186):** instead of "Is
  `vibey serve` running", it explains that the hub on your computer is not running, shows `vibey hub start` with a Copy
  button, and notes that closing a krypton app never stops the hub. It asks `/health/live` again after 2, 4, 8 ... up to
  60 seconds (30 while the hub answers), only while the app is in front, loads the screen again when the hub answers, and
  shows reachable or not, the address and since when on Home and Doctor. A phone still cannot start or stop a hub: the
  hub API has no such route, and none was added.
**A krypton notification about a question can now be answered from the notification** (#1698, part of #1665; the notification-actions slice). A review (`approval`, `deploy_demo_review`) or a choice with up to three options arrives with those options as buttons, and the design interview's question arrives with "Accept the suggested answers"; pressing one sends the same answer the Gates screen would, once, and a notification says it was answered. On iOS a button works only once the phone is unlocked and does not open the app. **A gate that spends never gets a button**: `NotificationPlanner.actionsFor` returns none for `budget_exhausted` and every `deploy_*` kind, and `answerFor` checks the gate's kind again when a button is pressed, so even a forged or stale notification cannot answer one; its notification only opens the app, where the answer is re-verified on the device as before (ADR-0068). If the hub is away or refuses, a notification says "Your answer was not sent" and opens Gates on a tap, so nothing fails silently. **Not done:** this works while the app is open or recently in the background, as notifications always have; a closed app still hears nothing (that needs the push relay of #1585), and on Android the unlock requirement is not enforced by the platform. The App Shortcut and the widget of #1698 are separate slices.
**The krypton app can share a project** (#1698, part of #1665; the Share slice). Each project card on Home has a **Share** button that opens the system share sheet with one sentence, for example "Greeter is in BUILD, cycle 2 of 5." On a browser with no share sheet it copies that text and says so. What may leave the device is decided in one place, `ShareComposer`, which reads the project's name, phase and cycle by name and nothing else: a test hands it an object carrying an id, a token, a path and a cost and proves none of them reaches the message, and another proves the share sheet is called with only that text. **Not done:** a project's final summary is not shared (the app does not hold one), what else may be shared is the operator's call (the issue's open question 2, answered here by the plan's default), and the notification actions, App Shortcut and widget of #1698 are separate slices.
* **Deterministic book release engineering is now a first-class pipeline:** the new
  `pipeline-book-release-engineering` skill carries a manuscript from source inventory and
  quality audit through PDF, cover, EPUB, page-render evidence, artifact hashes, and an
  explicit human-review handoff. The release phase now also requires a machine-readable
  release-readiness contract for metadata, exact keyword cardinality, research apparatus,
  dated pricing sources, unit economics, and retailer page-limit feasibility; deliberate
  external-format exceptions remain visible warnings. The book-production skill now names that release phase,
  and the catalogue synchronizer keeps plugin and skill counts derived from the marketplace
  tree rather than hand-maintained. #1830.
* **`[build.slicing] max_children` and named epics:** the cap that decides how deep a plan is sliced is a key
  (default 8, at least 2), and a work item may name its feature set in `epic`, which both decomposers now ask the
  model for; consecutive items under one name form one named epic. Every claudeloop lane also gets
  `--deep-research` beside `--web-search` (claudeloop only records it). ADR-0092, #1666.
**Every documented command example is now proved to run as written** (#1616, doctrine 3). A `@vibey/core` test feeds each `example` in the one command table through the slash parser and requires it to resolve to the command it documents, so a typo in an example, or a renamed slash word, fails the build instead of leaving the README and the table agreeing with each other while both are wrong. It proves syntax only: it cannot show that an id or path inside an example exists.
* **krypton desktop starts this computer's hub, and never stops it on quit (#1186):** opening the app with no hub running
  runs `vibey hub start` in the background (a setting, on by default, and only for *This computer*), and Start, Stop and
  Status are in the header menu, the Settings page and the tray menu. A failed start is a note in the connection status,
  never a pop-up, and the offline banner says what krypton is doing instead of "run `vibey serve`".
**krypton desktop has a Keyboard shortcuts dialog, and its icon-only controls are named for screen readers** (#1699, part of #1665). The header menu gains **Keyboard shortcuts** (`Ctrl+?`), which lists every command and its keys. The menu, that dialog and the registered accelerators now read one table (`kr-commands`), and krypton refuses to start if the table and the registered actions disagree. Refresh, Main menu, Start a project, each project's actions menu and the warning marks carry explicit accessible names, and a test fails when an icon-only control is made without one (a heuristic over the source, said so). Not done, and recorded as "not run" in the new `clients/desktop/ACCESSIBILITY.md`: no one has run Orca or VoiceOver over it, and the Linux tray has never run against a real StatusNotifier host.
* **`vibey doctor --json`:** prints one document on stdout instead of lines -- `ok`, `mode`, `checks`, `engines`, `postgresql` and `notes` (`--cluster` has `ok`, `mode`, `checks` and `notes`) -- with the text form's exit codes and its output byte-identical without the flag. Doctor's output now goes through one seam (`cli/doctor_output.py`): each emission carries the exact line it always had plus the structure the caller already held (an engine's fields, a conformance check, the PostgreSQL status, a cluster check), so the document is not a pattern matched over text. Only the sections that already print `MARK name detail` are read back, by one parser; a line that fits no known shape is kept verbatim, never dropped. `note:` lines and refusals go to stderr, and a refusal prints no document. A failed `--install-postgres` still prints the document, with `ok` false. Closes #1686.
`EmailPort.send_email` takes an optional `idempotency_key` naming one logical message. `ForwardEmailAdapter` derives a stable `Message-ID` from it (`<vibey.<32 hex>@<from domain>>`) as a courtesy to receivers; SMTP cannot deduplicate, so the surface lane guards the send. `InMemoryEmail` records each key in `sent_keys`. `ForwardEmailAdapter` also refuses a non-positive `timeout` with `ValueError("timeout must be positive")`.
`ForwardEmailAdapter` opens its connections through a declared `connector` seam (`SmtpConnectorInterface`, default `STDLIB_SMTP`) whose `plain` and `implicit_tls` calls require a `timeout`, so a test can substitute the relay without patching `smtplib`.
* **Every error has a permanent code, and `vibey explain` explains it:** guarded commands now end an error's output with a code line (`(E0040: run `vibey explain E0040`)`) after the unchanged `Error: <message>` first line and any next-step hint. `vibey explain CODE` prints the cause and what to do (no database needed), `vibey explain --list` prints them all, and an unknown code exits 2 naming the nearest. The codes live in one declared table, `src/vibey/cli/error_codes.toml`, with an entry for every concrete `VibeyError` subclass (73 today); `docs/reference/errors.md` is generated from it by `scripts/error_catalog.py`, and a test fails for an error type with no entry, an entry naming no class, a reused code, or a hint missing from its fix. Codes are never reused or renumbered. Commands outside `guard()`, `vibey state` and the hub's HTTP error bodies do not carry codes yet. #1691.
**The documented first hour is now timed every week, with a named owner and a quarterly survey** (#1692). `scripts/first_hour.py` performs CONTRIBUTING.md "Your first hour" (clone, `vibey-gh setup`, the first test, the chaos test against PostgreSQL) in an empty directory on a GitHub-hosted runner, times each step, and appends one line to `docs/architecture/evidence/first-hour.jsonl`; the guide's generated block states the latest complete run, what the runner stood in for, and the owner. A run that fails part-way is recorded with its failing step and never becomes the stated time. In the months `scripts/first_hour.toml` declares, one survey issue opens and every answer is folded into `docs/architecture/evidence/first-hour-survey.jsonl` by comment id, so a late or out-of-order answer is read once and none is skipped. The first measurement lands when the `First hour` workflow first runs; until then the guide says "Not yet measured".
* **Heretic v2 sovereign model default, `vibey mcp` + `vibey connect`, and chat-first krypton clients:** `gptossloop` and the sovereign DESIGN and DECOMPOSE providers now default to the `heretic` variant of GPT-OSS 20B (`hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE`, derived from `p-e-w/gpt-oss-20b-heretic-v2`), with `stock` (`gpt-oss:20b`) selectable via `VIBEY_SOVEREIGN_MODEL=stock` or `--ollama-model stock` (ADR-0099). `vibey mcp` and `vibey connect` plug vibey into Claude Code, Claude Desktop, Codex, Cursor, VS Code, and Gemini CLI over MCP as a scoped `agent` principal (`agent.token`, `[hub] agent_scopes`, never `spend` by default), and `POST /api/v1/chat/messages` powers a chat-first primary workspace across krypton desktop, mobile, web, and VS Code (ADR-0100).
* **`--json` for `vibey engines`, `vibey cost` and `vibey ledger show`:** each prints one document on stdout, with a message such as there being no project on stderr and every exit code unchanged. `engines --json` is `{"project_id", "engines": [...]}` with the nine keys `status --json` already carried under `circuits` (that code now writes both, so they cannot disagree). `cost --json` is `vibey budget show --json`'s project id, name, cycle, caps, spend and `exhausted`, plus each engine's BUILD spend across all cycles as `cost_usd_all_cycles` (the database column is called `cost_usd_cycle` but accumulates across cycles). `ledger show --json` is every field of every event, in `ledger search --json`'s shape. The text output is byte-identical, `vibey --help`'s footer now names every command that takes `--json`, and `engines` and `cost` moved out of `main.py` into classes with interfaces. `engines` and `cost` now run under `guard()`, so an unset `VIBEY_PG_URL` is a sentence with its error code and exit 3 instead of a traceback; `--traceback` on those two commands keeps the raw Python error reachable. `vibey doctor --json` is not part of this change. Part of #1686.
* **Every claudeloop lane is launched with web search:** `run --web-search` is off unless asked for, and the BUILD
  path never asked. Engines now declare `skills` and `web_search` with their evidence, `vibey` reports what each lane
  is not shown to have, and the known gaps (the local runner has no MCP, codexloop is unknown) are pinned in a test so
  they cannot widen unseen. `claudeloop-local` is unchanged: its backend refuses web search. ADR-0092, #1666.
* **The public ledger export publishes `_redactions`:** every published kind keeps the record of what was redacted in its payload -- a list of `{path, class}` entries, the JSON Pointer to the redacted field and why -- without the kind having to name it, so a reader can tell that a field was redacted, where and why instead of meeting a bare `[REDACTED]`. An entry never carries a value, a hash of one or its length: any other field is withheld and counted, and so is an entry that is not a pointer and a class of the usual shape. The design question the issue left open is settled as the first option it listed: where a segment of a path is itself private (the last one of a `private-detail-key` entry, whose key *is* the private detail, or any segment that is an address or a path) it is published as `[private]` and counted as a replaced path. `[private]` rather than `~private~`, because a `~` starts an escape in an RFC 6901 pointer. A record with nothing redacted publishes no `_redactions` field. A rule set withholds it explicitly with `publish_redactions=False` (the billing projection does, and says why beside `BILLING_ALLOWLIST`); the new flag and `private_segment_token` are part of the rules' fingerprint. The producer of `_redactions` (#637) is not in the tree yet, so this is tested against fixture payloads; the end-to-end check waits on it. Part of #1723.
* **`vibey models` and eight named model families:** Qwen Coder, DeepSeek Coder, Codestral, StarCoder, Gemma, Llama,
  CodeLlama and CodeGemma, each with a starting Ollama tag, plus what the Ollama on this machine reports each model can
  do. Capabilities come from Ollama's own `/api/show`, never a table, because tool-calling cannot be read off a model's
  template. ADR-0093, #1662.
* **The local runner can use your MCP servers:** `gptossloop` and `qwenloop` gain `mcp_list` and `mcp_call`, two
  gateway tools over the stdio servers in `~/.claude.json` and `QWENLOOP_MCP_CONFIG`, never the worktree's `.mcp.json`.
  Two tools rather than every server's own, because a 32k-context model misuses a long tool list. Each call starts
  and stops its server, and every answer is marked untrusted. ADR-0092, #1666.
* **Large tasks are sliced into the four CDD layers before any runs:** `build.decompose` no longer hands the
  queue one flat list. A plan of more than eight items is grouped into epics, then phases, then a project (never
  more than the four layers of ADR-0039), each group runs to completion before the next, and every job records its
  `slice_path`. The whole plan is sliced, and judged, before any item is enqueued. ADR-0092, #1666.
* **There is one hub per user, and `vibey hub start | stop | status` run it** (#1186). `vibey serve` now holds an exclusive lock on `<state_dir>/serve.lock` and a second one refuses with the running hub's process id (exit 1) instead of splitting the paired devices and the port; the kernel drops the lock when a hub dies, so a crash leaves none behind. `vibey hub start` launches the hub detached (output in `<state_dir>/hub.log`) and is idempotent; `vibey hub stop` sends SIGTERM and never SIGKILL; `vibey hub status` exits 3 when none runs and reports a record whose process is gone as stale. Closing a UI never stops the hub. This is the engine side; the krypton UIs' own buttons and autostart follow.
**The README has a table of contents** (#853). A `## Contents` list after the first screen links to each of the README's other sections, so a reader on GitHub or on PyPI's page, which has no outline of its own, can jump to Install, Quickstart, Configuration and the rest without scrolling. A new meta test, `tests/meta/test_readme_contents.py`, keeps it true: one entry per `##` heading in order, each pointing at that heading's own anchor, so adding or renaming a section without updating the list fails the build instead of leaving a dead link. The list sits after the first screen, so `tests/meta/test_first_screen.py` still holds the first screen to the same contract.
* **Serial and found-document fiction now has a reproducible build method:** the new
  `pipeline-serial-fiction-production` skill makes every downstream file a pure function of the
  drafts. It carries the rules a three-volume log novel (248 logs, eleven document forms) learned
  by building by hand: one source with a `--check` at every generation step, a per-unit manifest
  instead of a driver in a scratch directory, computed facts, canon searched before it is written
  and reconciled honestly with the author's decision documents, standing style rules as a linter
  applied to every volume, found-document forms that are looked at as rendered pages, and
  determinism across machines. The release-engineering retrospective gains three failures from the
  same build: a font the CI runner's TeX packaging omitted (vendor it), a workflow that stayed red
  across merges unexamined, and unit tests that CI never ran. Plugin `content-engineering-pipeline`
  is now 0.3.0; the catalogue has 805 skills.
`SmsPort.send_sms` takes an optional `idempotency_key` naming one logical message. Kannel's sendsms CGI cannot deduplicate it, so the adapter accepts it and sends the same request as before; `InMemorySms` records each key in `sent_keys`. `KannelSmsAdapter` also refuses a non-positive `timeout` with `ValueError("timeout must be positive")`.
**A declared Linux distro now has to be proven by CI, or say it is not** (`scripts/minimum_specs.toml`, `tests/meta/test_supported_platforms_have_ci.py`; first slice of #1116). Each `[minimum_specs.linux.distros.*]` entry names the `ci.yml` `desktop` cell that proves it, or carries an explicit `pending` marker, and the new meta test holds that to the workflow: a missing cell fails, a Linux cell no distro names fails, and a release-numbered distro must say whether its cell is pinned, a claim the test checks against the runner and container. Today that is honest rather than flattering: `ubuntu-24.04` runs on the floating `ubuntu-latest`, so it is declared `pinned = false`, and `ubuntu-26.04` is `pending` until its pinned CI rows exist.
`build_app` hands the declared `[surfaces] adapter_timeout_seconds` (or `VIBEY_SURFACES_ADAPTER_TIMEOUT_SECONDS`) to every real surface adapter, so the bound on each call is one declared key instead of a constant per adapter. The Redis cache adapter's bound moves from its own 5 seconds to the declared default of 10.
**`[surfaces] adapter_timeout_seconds` declares the bound on a surface adapter's network calls** (#726). An integer from 1 to 600, default 10, overridden by `VIBEY_SURFACES_ADAPTER_TIMEOUT_SECONDS` (doctrine 12.c: a declared key with an environment override and a stated default, never only a constant). Out-of-range and non-integer values are refused by name. The adapters' built-in `timeout` default, `DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS`, is now 10 seconds (it was 30 in the first adapter fix), so the key's default and the adapters' agree; nothing yet passes the configured value to the adapters.
* **A model with no tool-calling can be driven through a text protocol:** `tool_protocol = "auto"` (also `native`,
  `text`) carries tool calls as `<tool_call>` text for a model its Ollama reports without `tools`, instead of sending a
  tool list Ollama rejects. The run says when it is in use. Measured on a small BUILD task it is about twice as slow
  per turn and did not make Llama 3.1 8B or DeepSeek Coder 1.3B build correctly (0 of 8 and 0 of 3, against 1 of 3 for
  `gpt-oss:20b`); the method and numbers are in `docs/architecture/evidence/`. ADR-0093, #1662.
* **Worked examples at the end of six commands' `--help`:** `new`, `answer`, `gates`, `projects`, `doctor` and `watch` now end `--help` with one or two runnable examples, kept in one table (`vibey.cli.command_examples`) and checked by a test that resolves each line against the real command tree with the command's own parser, so a renamed flag or removed command fails a test instead of rotting. `vibey new` now describes `NAME` (a label, not required to be unique) and `vibey answer` describes `GATE_ID` and the `QUESTION_ID=ANSWER` pairs, in place of the bare `{name}` and `{gate_id}`. Rarely used options are grouped under named panels (`new`: Spending and turn limits, Skills, Advanced; `doctor`: Recording, In-cluster preflight, Capacity probe; `answer`: Advanced; `gates`: Reminders), and the shared `--ignore-sabbath` option sits under Advanced in `new`, `work` and `worker`. No option was renamed, removed or given a new default. #1687.

#### Bug Fixes

* **The mobile and web app's empty state names a command that exists:** it told a newcomer to start a project with
  `vibey run`, which has never been a command. It now says where a project is started (`@krypton /new` in VS Code,
  `vibey new NAME --repo PATH` in a terminal) and that its questions will wait under Gates. A device also says
  plainly, rather than failing, that starting, pausing or unwinding a project is done on the host.
* **The krypton mobile app builds again:** `react-native-reanimated` and `react-native-worklets` are pinned to the
  versions Expo SDK 57 declares (4.5.1 and 0.10.1). They were only transitive, so a lockfile re-derivation could
  and did resolve Reanimated 4.2.2, which does not support React Native 0.86 and failed the iOS `pod install`.
  `expo-camera` and `expo-notifications` move to the patch versions the SDK expects, so `expo-doctor` is clean.
* **The backlog loop comments once on a newly triaged issue:** an entry the loop records for an issue it just
  triaged (no probes yet) used to evaluate as `OPEN` while its stored verdict was `NEEDS-TRIAGE`, so the
  idempotency guard missed and each such issue was commented on a second time. It now keeps `NEEDS-TRIAGE`
  until probes are added.
* **`vibey-gh doctor` no longer reports a false error on this repository's own configuration:** it called
  `[version] regenerate` (and the two legacy `[documentation]` names the loader still accepts) keys vibey-gh ignores.
  Its key list is now checked against the keys the loader reads, and doctor is run over every configuration the
  repository ships, so the list cannot drift again unnoticed.
* **`pip-audit` is green again:** `pypdf` 6.19.0→6.21.2 (eight advisories), `black` 26.5.1→26.10.1
  and the OpenTelemetry family 1.44.0→1.45.1 (`opentelemetry-api`/`-sdk`, the 0.66b1
  instrumentation packages and `azure-monitor-opentelemetry` 1.8.11), which have to move
  together. `Gate 7 - pip-audit` was failing on `develop` itself, which held every pull request
  in the repair state.
* **`actions/setup-java` 6.0.1→6.1.0** in the release-binaries workflow, still pinned to the full
  commit SHA that the `v6.1.0` tag resolves to.
* **`vibey watch` no longer takes over a pipe:** run with its input or output piped or redirected it printed
  the full-screen escape sequences (colour even with `NO_COLOR` set) and never exited, so a script or an agent
  hung on a screen it could not read. It now prints the same snapshot as `vibey status` and exits; `--replay`
  without a terminal is a usage error.
* **An advisory whose fix no dependent can take no longer blocks CI forever:** an exception may declare
  `fix_unreachable`, which lets it stand although a patched release exists when no package that depends on it accepts
  that release (a major above every dependent's range). The gate checks itself that the package is dev-only in the
  lockfile and refuses the key for one that ships; the 30-day expiry still applies. Used for `@azure/msal-node`
  (GHSA-xcx6-jx8p-x3h5), reached only through `@vscode/vsce`, whose every release pins the vulnerable major.
* **The krypton app takes the patched `decode-uri-component`, which clears the advisory gate:** GHSA-qr28-fpjm-wq7f
  (high, a denial of service through quadratic replacement of percent-encoded runs) affects every release up to 0.5.0,
  and the only dependent, `query-string@7` under `expo-router`, pins `^0.2.2`, so the lockfile could not move. An npm
  `overrides` entry takes 0.5.1 (ESM-only; Metro and Jest load it, and the web export builds). Retire the override when
  `expo-router` moves off `query-string@7`.
* **The desktop `hub-client` test no longer fails the `krypton desktop (ubuntu)` job on leaked TLS tasks:** LeakSanitizer
  reported 202 bytes in 4 allocations, errors created in glib-networking worker threads by TLS handshake and close tasks
  that the test never let the main loop collect. The pinned-pairing test now releases its clients before it stops the hub,
  and a stopped TLS hub runs the main loop until it is quiet. Leak detection stays on; no suppression was added.
* **Krypton no longer installs the vulnerable `node-forge` release:** the app lockfile now
  resolves the Expo CLI transitive dependency to `node-forge` 1.4.2, and the expired,
  obsolete advisory exception has been removed. The high-severity advisory gate now passes
  without an exception for the package.
The backlog killer's pause comment in `scripts/daily_lanes.toml` says how to end the pause ("Switch it back on"), which `tests/meta/test_daily_lanes.py` requires of a paused lane and #1809 left out, turning `gates` red on `develop`.
The Infisical, Garage and RabbitMQ-management adapters refuse a non-positive `timeout` with `ValueError("timeout must be positive")`, so a zero or negative bound can no longer reach the socket as "no bound at all".
**The SMTP email adapter bounds every connection** (#730). `ForwardEmailAdapter` opened `smtplib.SMTP` and `SMTP_SSL` with no timeout, so a relay that accepted the connection and never answered blocked the sending thread for ever. It now takes a keyword-only `timeout` (default `DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS`) and passes it to both; a connection that exceeds it raises `TimeoutError`.
The OpenBao and Nextcloud adapters refuse a non-positive `timeout` with `ValueError("timeout must be positive")`, so a zero or negative bound can no longer reach the socket as "no bound at all".
**The Plane, BookStack, OpenBao and Infisical adapters bound every HTTP call** (#727). Each took its opener with no timeout, so a server that accepted the connection and never answered blocked the calling thread for ever. Each adapter now takes a keyword-only `timeout` (default `DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS`, 30 seconds, in `vibey.domain.config`) and passes it on every request; a call that exceeds it raises what `urlopen` raises. Nothing else about the adapters changed.
**The Nextcloud, Garage, RabbitMQ, Matrix, Wazuh and Kannel adapters bound every HTTP call** (#728, #729). Like the four adapters before them, each took its opener with no timeout, so a server that accepted the connection and never answered blocked the calling thread for ever, and a hung SIEM sink did exactly what its port promises never to do. Each adapter now takes a keyword-only `timeout` (default `DEFAULT_SURFACE_ADAPTER_TIMEOUT_SECONDS`) and passes it on every request. The RabbitMQ bound lives in `RabbitMqManagementApi`, so the queue inspector's own calls are bounded too. A call that exceeds it raises what `urlopen` raises.
**A process with no `vibey.toml` now reads its operational surfaces from the environment** (#323). `build_app` loaded the environment overlay only when `./vibey.toml` existed, so a Helm worker (which runs in `/work` with no file) ignored the `VIBEY_TRACKER_*`, `VIBEY_DOCS_*` and the other surface variables the chart injects, and every surface stayed in memory. A new `StartupConfigResolver` reads the file when there is one and the environment otherwise, and says once in the log when a `vibey.toml` or a variable cannot be used instead of swallowing it. A process with neither behaves as before. `load_config_from_path` takes the environment as a parameter, and `load_config_from_environment` is new.
* **A refused tool call no longer ends a local run:** a model that asked to read an absolute path (`/x.py`) or one
  outside the worktree crashed the whole run with a `ValueError`. Every tool now returns the refusal as an answer for
  the model to correct. Found by the model benchmark in ADR-0093, #1662.
* **A web-search query no longer keeps the gaps a file path leaves behind:** the whitespace pattern in
  `web/research.py` had been written as `\\s+`, which matches a literal backslash and `s`, so a context such as
  "Fold `/ministry` from /Users/x/y into this site" reached the search backend with runs of spaces and was never cut to
  its 160 characters. The pattern is `\s+` again. Found when `develop` went red, #1713.

#### Documentation

**Every `vibey` command in the CLI reference has a copy-pasteable example** (#846). Each of the 34 `## \`vibey ...\`` sections of `docs/reference/cli.md` now carries a fenced `bash` block under its introduction, using flags and subcommands the section itself documents. The change only inserts lines: no existing prose or table row moved.
**Every table in the configuration reference has a copy-pasteable `vibey.toml` snippet** (#847). The 25 `## \`[table]\`` sections of `docs/reference/configuration.md` that had none (`[project]` through `[siem]`, including `[failover]`, `[supervisor]` and `[hub]`) now carry a fenced `toml` block right under their field table, using only keys that table documents. The snippets are checked to be valid TOML and, for the tables `parse_config` reads, to load. Secrets are `REPLACE_ME` placeholders. Only lines were inserted.

#### Miscellaneous Chores

The backlog killer is paused (`[backlog_killer] enabled = false` in `scripts/daily_lanes.toml`), so no CI workflow dispatches work to the operator's own machine: its `backlog` prompt was the one job on the `[run.sovereign]` self-hosted runner. Set the key back to `true` to resume.

### From 4.5.0 (2026-10-22)

#### Features

* **AI voice in reasoning:** every model prompt now states that the singular self-reference
  rule governs the model's hidden thinking and reasoning channel as much as its final
  answer, so self-talk cannot use `we` for the model alone. ADR-0089 and proposed
  sub-doctrine 12.m carry the distinction.
* **AI voice:** every model prompt now requires singular `I` for AI self-reference and
  second-person `you` for the operator; inclusive `we` is reserved for direct speech that
  genuinely means both. ADR-0089 and proposed sub-doctrine 12.m make the distinction durable.
* **pr-af as the declared default reviewer:** Agent-Field `pr-af` reviews every pull
  request's exact head from a GitHub-hosted runner by default, with the operator's own
  runner as an opt-in venue. Its own merge gate is authoritative while it has a verdict; a
  missing secret, an unreachable control plane or a spent budget leaves no verdict, so the
  sovereign/paid lane decides instead. ADR-0090.
* **pr-af on a local model, balanced with OpenRouter:** the venue now chooses pr-af's
  model. `[pr_automation.pr_af] host_provider = "local"` has the operator's own runner
  review on the model the sovereign lane already serves (free) while its heartbeat is
  fresh, and the hosted runner keeps the inexpensive OpenRouter model otherwise.
  `hosted_enabled = false` drops the paid venue, so a repository can review on its own
  hardware and never hold an OpenRouter key. The local path is a compose override layered on
  the pinned checkout, and it blanks the router key inside the container. A local model may
  block the gate but does not pass it alone (`local_verdict_passes`, false by default).
  Off by default and not enabled in this repository: a one-file bump took over 45 minutes on
  `gpt-oss:20b`. ADR-0090.

#### Bug Fixes

* **`vibey-gh advisory-check` can report an advisory-service outage as a warning:** a
  network timeout or 5xx from the npm advisory endpoint now says which service did not answer
  instead of `npm audit failed:` with no reason. The gate still fails closed by default; a
  repository may set `[advisories] on_unavailable = "warn"` to print a `::warning::` naming
  the workspace and continue unaudited, and this repository does. A real advisory, a
  malformed report or a missing lockfile still fails.
* **The claudeloop stream viewer no longer crashes when its thinking indicator ticks during
  teardown:** the 0.5-second thinking tick queried `#thinking-bar` with no guard, so a tick that
  landed while the screen was being replaced or closed raised `NoMatches`, which showed up as an
  intermittent `test_prev_turn_replay` failure on the release commit. It now waits until the bar
  exists, like the live and replay ticks, and retries on the next interval.

### From 4.4.0 (2026-10-11)

#### Features

* **`vibey worker --auto-record-research-gaps` and `--autonomous`:** DESIGN research on a local
  model has no search backend and no evidence directory unless you set one, so it parked a
  `research_evidence` gate per topic and an unattended run sat there (three at once on a real
  project: `prior-art`, `libraries`, `api-docs`). `--auto-record-research-gaps` makes research
  record the topic as not researched and go on, answers a gate already parked so it runs again,
  and the spec says what was not researched, so nothing is invented. `--autonomous` is every
  switch that is safe to leave on for an unattended run in one flag: `--auto-answer`,
  `--auto-accept-all` and `--auto-record-research-gaps`. It never turns on `--auto-publish` (that
  sends the work to GitHub), a deployment or a spending gate. Both act on one project.
* **`vibey doctor --conformance`:** the wait for an engine's run directory is now set by
  `VIBEY_CONFORMANCE_POLL_SECONDS` (seconds; default unchanged at 30). A local model on
  ordinary hardware needs far longer than a hosted engine to answer a first turn, and the
  fixed window failed `run_dir_shape`, `snapshot_schema`, `done_marker` and
  `structured_verdict` together for a reason that was the host's speed, so the only way to
  record conformance for gptossloop was to edit the installed package. A value that is not a
  finite number above zero is refused with exit 2, naming the variable, before any engine is
  started; unset keeps the default.
* **`vibey doctor` says what Ollama is holding:** with a local engine switched on, an `ollama`
  line asks the server which models are loaded and warns when the configured model sits at a
  context above `VIBEY_OLLAMA_CONTEXT`. Ollama reloads a model whose context differs from a
  request's, so a model warmed up at a very large window and left resident made the first real
  DESIGN request pay for a reload and time out at 900 seconds, with nothing flagging it: the
  server was healthy and the model was loaded. The line names the fix (`ollama stop MODEL`).
  It prints host and port only, never a URL's credentials, is `SKIP` when no server answers,
  and is never a failure.
* **sovereign runner:** the egress gate now logs every decision on its standard output
  (`docker logs vibey-egress`): `egress ALLOW github.com:443`, or `egress DENY example.com:443
  -- not on the allowlist (add the host to [runners] egress_allow)`, with a reason for each of
  its refusals (not listed, not a host:port, does not resolve, resolves to a non-public
  address, upstream down, a model request that is not one of the four allowed). Before, a job
  step that failed on an unlisted host got a bare 403 and the gate said nothing. Only where a
  request was going and why it was refused are written: a host and port, or a method and path,
  never a header, a body, URL credentials (`user:token@host`), a query string or a fragment,
  and client-supplied text is cleaned and cut so it cannot forge a line.
  The log is capped (600 ALLOW and 600 DENY lines a minute, with one line saying how many were
  dropped) and the gate container's log is rotated at 5 MB x 3 files, so a runaway job cannot
  fill the disk.
* **`--ignore-sabbath`:** `vibey new`, `vibey work` and `vibey worker` take a flag that runs
  that one command through the Sabbath window (sub-doctrine 8.i), which would otherwise
  decline with exit 75 or leave the worker claiming nothing. It is the operator's choice
  for one command and is never stored: there is no `vibey.toml` key for it. When a window
  would have held, the command says so on stderr and names when the rest would have ended.
  Before, the only way through was `VIBEY_SABBATH_ENABLED=0`, which switches the check off
  silently for a whole shell.
* **`vibey llm tail` shows every phase, and follows each new session by itself:** the tail
  followed only the sovereign DESIGN and DECOMPOSE calls, so it went quiet exactly when BUILD
  began, an hour into a run. The worker now notes each engine session in the wire log (a
  `session` record naming that run's `events.jsonl`; ids and paths only), and the tail follows
  the newest one: every tool call and a one-line result (a failing shell command shows the tail
  of its output), the streamed answer, the model's reasoning, and each turn's time and tokens.
  When a new run starts, it switches to it by itself, finishing the old one first. The runner
  now records each turn's reasoning as an event (capped at 4000 characters), which it had only
  counted. Nothing changes unless the wire log is on (`-vvv` or `VIBEY_LLM_WIRE_LOG`).
* **`vibey llm tail` and the LLM wire log:** `-vvv` documented "full payloads" and the
  sovereign DESIGN and DECOMPOSE providers' traffic to Ollama reached no log at all, so a call
  that ran for fifteen minutes showed nothing until it returned. With `-vvv` (or
  `VIBEY_LLM_WIRE_LOG=path`) the client now streams the reply and appends every request, every
  streamed piece of reasoning and answer, and the model's counts and timings to a JSON-lines
  wire log; `vibey llm tail` follows it live, starting at the latest call (`--all`,
  `--no-follow`, `--raw` and `--max-chars` adjust it). The log is redacted by the ledger's
  redactor, with streamed text held to a whitespace boundary so a credential cannot be split
  across two pieces, and is created readable by its owner alone. Without the switch nothing
  changes: one blocking request, no file.
* **A local session's context stays small instead of growing with every turn:** measured on a
  real 130-turn session, every token of growth was a tool result (search 45%, open_file 20%, find
  15%, shell 14%) and the session read 3.8M tokens to make seven writes, because each turn resends
  the whole history. `qwenloop` now keeps only the newest four tool results whole (plus the last
  shell result, the freshest verdict) and reduces older long ones to a one-line stub the model can
  re-ask; replaces the body of an older `write_file` / `edit_file` call, which is on disk, with a
  note; folds long shell output to its first 20 and last 40 lines; answers an identical read whose
  result has not changed with "same result as turn N"; and shows the model, at the end of every
  request but never in its history, which of the item's planned files are written and how the
  last command ended. A new `outline` tool lists a file's declarations (or only its exports) for a
  few dozen tokens, so the engine need not read a file to learn what to import. Default limits are
  tighter: `search` 40 matches, `find` 60 paths, 160 characters a line, 12,000 characters a tool
  result (a whole 435-line README still fits). Every request's size is recorded by what it is in a
  `context.composition` event. Replaying the recorded session through the new policy keeps the
  context near 5,000 to 10,000 estimated tokens where it grew to 48,000, 75% fewer tokens read over
  the run. Each lever is a field of `ContextEconomy`; `ContextEconomy.off()` restores the old
  behaviour, and the limits are the existing `[tools]` settings.
* **`vibey worker --local-max-turns N|unlimited` (and `VIBEY_LOCAL_MAX_TURNS`):** the turn limit
  every local runner session (gptossloop, qwenloop) is started with. A BUILD piece runs at effort
  `low`, which the engine table maps to `--max-turns 16`; a small local model that needs many tool
  calls to read a repository hit it on the very first piece (`reason: turn_limit` at turn 16). A
  turn limit is a cost control and a local model costs nothing per turn, so the setting replaces
  every effort's limit with a number, or with `unlimited`, which is handed over as 100000, a count
  no session reaches. A session still ends when it reports the task done, is stopped or fails.
  Paid engines keep their limits and ULTRA (which has no flag) stays as it is. A bad value exits
  with a usage error naming the setting. `vibey retry` passes it through after `--`.
* **`vibey new --accept-spec-json FILE` skips DESIGN:** a spec an operator has already reviewed
  makes the DESIGN interview, its research and its spec synthesis work whose output is thrown
  away, and `vibey worker --accept-spec-json` could only act once every DESIGN job had settled, so
  all of it ran first (a real run then hung on three research gates for evidence nobody needed).
  Given the spec at creation, the project moves into DESIGN with no interview job, the spec is
  saved and accepted at once through the same acceptance guards as `vibey design accept` (visual
  design declined, the ledger naming `new-with-spec`), and BUILD's decomposition is enqueued. A
  spec that cannot be read is a usage error before any project exists; one the acceptance refuses
  leaves the project in DESIGN with the spec saved, so `vibey design accept PROJECT --spec-json
  FILE` finishes it. The worker's `--accept-spec-json` keeps its meaning for a project already
  interviewing, and its help now points here.
* **`VIBEY_OLLAMA_TEMPERATURE`:** the sovereign DESIGN and DECOMPOSE client always sampled at
  temperature 0, so every attempt of a job that failed was the same request and failed the same
  way: a `build.decompose` whose plan was rejected (verification ran a script a later item
  creates) used all seven attempts on the same two plans, and granting more would have repeated
  them. The setting (`0` to `2`, default `0`, so nothing changes unless set) lets an operator
  make attempts differ. A bad value exits 2 before any engine starts.
* **`VIBEY_OLLAMA_THINK` and `VIBEY_OLLAMA_RETRY_CONTEXT`:** two settings for the sovereign
  DESIGN and DECOMPOSE client. `VIBEY_OLLAMA_THINK` sets the reasoning level of the *first*
  request, where before only the retry could be told to reason lightly, so a first attempt no
  longer has to spend itself reasoning before it is retried. And a reply cut short because the
  prompt filled the window now gets a retry that opens a larger one, up to
  `VIBEY_OLLAMA_RETRY_CONTEXT` (default 32768), where before it asked again inside the same
  window and failed the same way: live, a 6504-token prompt in an 8192 window left 1688 tokens for
  the reasoning and the answer, and the retry was given the same 1688. `vibey llm tail` also
  shows how long a response spent loading the model and reading the prompt, which a token rate
  never reveals.
* **Publishing a finished project:** the last step of a delivered project can now get its work
  off the machine. With `[publish] mode = "interview"` or `"auto"`, declining deployment no
  longer finishes the project: a `review.publish` job pushes the integration branch and opens a
  pull request (a draft by default), or, for a project with no remote, creates a new GitHub
  repository (private by default) and pushes to it, and only then is the project DONE. The
  `interview` mode raises a `publish_interview` gate showing exactly what would be pushed and
  where; `accept_defaults` publishes that, `skip` finishes locally (its declared default, and
  it never times out to a default), and `custom` changes named fields. `vibey worker
  --auto-publish` answers it `accept_defaults`; it is its own flag, never implied by
  `--auto-accept-all`. Nothing is forced and the base branch is never pushed to. Because a work
  item can write the repository's git config, publishing refuses one that sets a command git
  would run (`core.sshCommand` and similar) and a remote that is not an https or ssh address,
  and runs git with hooks off. It needs `gh` logged in; otherwise the job parks on an
  `engine_misconfigured` gate. `[publish] mode` defaults to `off`, so nothing changes unless
  set. Before, a run ended on a local branch and the push was by hand.
* **`vibey recover --stop-workers`, `--grace` and `--dry-run`:** one command for a stuck queue.
  `vibey recover` only reset the database rows, so a worker that was still alive (or whose
  terminal had closed behind a hung runner) kept its jobs and had to be hunted down with `ps`
  and `kill` first. `--stop-workers` lists every `vibey worker` this user is running, and
  everything each started, signals them (SIGTERM, then SIGKILL after `--grace`), and only then
  resets the leases. It never touches another user's processes, itself or what started it, and
  if anything survives SIGKILL it exits 1 without resetting a lease, since resetting a live
  worker's leases would run its job twice. `--dry-run` shows the plan and the count and changes
  nothing.
* **A repair that cannot change the failure parks a `repair_not_converging` gate instead of
  repairing again:** a real run spent about four hours and twenty sessions on one work item whose
  build failed the same way every time (a `node_modules` holding nothing but a Vitest cache, so
  the Next.js package could not be found), because the repair rounds were only counted, and
  `--auto-answer` granted more each time the count ran out. Verify and integrate now also compare
  each failure with the last two raised for the item, reading paths, ids, numbers and whitespace
  as the same. A failure that has survived two repairs unchanged parks the item with the failure
  quoted and a pointer at the environment, where the old behavior raised a third identical
  finding. The gate is never auto-answered, so `--autonomous` stops there. Any answer resumes the
  repairs with a fresh count: what was raised before a person's answer is no longer held against
  the item. A finding with no recorded text never counts as unchanged.
* **`vibey retry PROJECT_ID`:** one command to get a stalled project moving again. It stops this
  user's `vibey worker` processes as `recover --stop-workers` does, answers each of the project's
  `attempts_exhausted` gates with a grant (`--max-attempts`, default 10), and with `--start-worker`
  starts `vibey worker --project PROJECT_ID` detached, passing along every argument after `--`
  and appending to a per-project log (`--log` to choose it). Before, that was `recover`, `gates`,
  `answer --raw '{"max_attempts": N}'` and a hand-written restart script. Only exhausted-attempts
  gates are answered; any other open gate is a decision and is only named. Each grant is a named
  request, so running it twice answers a gate once, and `--dry-run` says what each step would do.
* **`vibey search` and `vibey fetch`, and web search for every loop:** vibey now owns a web
  search, so a DESIGN stage with no operator reading no longer ends in a `research_evidence`
  gate for lack of evidence a search would have found, and any engine that can run a command can
  look things up. Backends are SearXNG (`VIBEY_SEARXNG_URL`, keyless, reaches sessions) and
  Brave (`VIBEY_BRAVE_API_KEY`, the research stage only; the key is never passed to a session).
  `fetch` refuses private, loopback and metadata addresses on every redirect hop. Results carry
  an untrusted banner and evidence is quoted text with its URLs, never a summary. `vibey worker`
  adds a "Web access" note, with the absolute path of the running `vibey`, to every run's plan
  and passes the non-secret `WEBSEARCH_*` settings to sessions (the qwenloop and gptossloop
  runner's shell now admits them). gptossloop and qwenloop also get native `web_search` and
  `web_fetch` tools, which run the same `vibey` commands. codexloop and claudeloop-local have no
  engine-level search beyond the command in their plan. Before, the only way past a research gap was to write reading
  material by hand.
* **`vibey worker --auto-accept-design` and `--accept-spec-json`:** an unattended local run no
  longer stops at `vibey design accept` once the operator has already decided. The flag accepts
  the project's DESIGN spec when DESIGN has settled (no DESIGN job of the cycle unsettled, a
  spec present), through the same acceptance service and guards as the manual command, so an
  open blocking question still refuses it. With `--accept-spec-json PATH` it imports that
  reviewed spec first, as `design accept --spec-json` does. It is the operator's consent for one
  worker and one project (refused with `--all-projects`), says what it will do at startup, never
  opts into VISUAL_DESIGN, accepts once, and the ledger's visual-design event records
  `accepted_by: auto-accept-design`. `--auto-answer` is unchanged and still never answers an
  acceptance. Before, an accepted-in-advance spec still waited for a person to run the command.
* **`vibey worker --auto-accept-review`, `--auto-finish-local` and `--auto-accept-all`:** the
  rest of the human decisions between DESIGN and a finished local project can be given in advance
  too, each a separate flag for one worker and one project (refused with `--all-projects`).
  `--auto-accept-review` answers the REVIEW approval gate `accept` (never `changes` or `cancel`),
  `--auto-finish-local` answers the deployment choice `local_only` (never `deploy`), and
  `--auto-accept-all` is those two with `--auto-accept-design`. They are not `--auto-answer`, so
  the interview and retry gates stay yours unless you add it, and the startup line names exactly
  what the worker will answer. A deployment gate (`deploy_acceptance` is consent to change real
  infrastructure) and a spending gate are never answered by any flag. Before, an unattended run
  stopped at every acceptance.
* **`vibey worker --auto-answer`:** a worker the operator starts with the flag answers its
  project's interview and retry gates itself, so an unattended local run is no longer stopped by
  gates that are not decisions. The DESIGN interview's questions get their own defaults;
  `escalation_exhausted` gets `{"max_attempts": 10}`, `verify_repair_exhausted` and
  `integrate_repair_exhausted` get `{"max_rounds": 6}`, and `delivery_exhausted` is delivered
  once more. A spending gate (`budget_exhausted`), `engine_misconfigured`, `research_evidence`,
  an approval and a review are never answered, and each sweep names the ones it left. The
  consent is the flag, for one worker and one project (`--all-projects` is refused) and nothing
  is stored, so silence is never read as consent (sub-doctrine 12.d). Answers stop after
  `--auto-answer-limit` (default 30), each is recorded on the ledger as `GateAnswered` by
  `auto-answer`, and a replayed sweep is a no-op. Before, the only way through was a shell loop
  around `vibey answer`.

#### Bug Fixes

* **The in-memory AWS adapter and its test pass the lint and provenance gates:** two unused imports in
  `vibey.infrastructure.aws.adapter`, an unsorted import block and a deprecated
  `datetime.utcnow()` in `tests/unit/test_aws_client_port.py`, the formatting of both files, and the
  fingerprint header that `aws/__init__.py` and that test were missing. They came in unchecked with
  the continuation lane's backlog run and turned `ruff check`, `ruff format --check` and the
  provenance check red on develop. No behaviour changes.
* **The local DECOMPOSE prompt knows a Node repository:** its base prompt says "prefer one pytest
  suite under tests/", which is right for Python and wrong elsewhere. On a Node project (a
  `package.json` and no `pyproject.toml` in the checkout) the plan for the ministry section came
  back verifying with `pytest -q tests/__tests__/*.test.ts` and `node -e "require('./src/lib/x')"`
  on a TypeScript file, neither of which can pass, and the plan was accepted and built before
  verification found out. The prompt now tells the planner to verify with the project's npm
  scripts, never pytest, and that `node` runs only `.js` and `.mjs`. Python repositories and a
  plan with no checkout see the unchanged prompt.
* **`gptossloop` DECOMPOSE places a criterion no work item claims with one short question,
  instead of regenerating the whole plan:** a local model that splits a plan into a chain of
  build pieces drops acceptance criteria, and the plan check answered every drop by asking for
  the entire plan again -- seven attempts and about eight minutes ending in an
  `attempts_exhausted` gate, for the sake of two ids. Now each criterion nothing claims is put to
  the model alone: which of this plan's items builds it, answered from an enum of those item
  ids (a grammar small enough to compile, so it cannot be malformed or name an item that is not
  there). The criterion is added to that item's acceptance and checked criteria, and the plan
  check then runs over the result as before, so an answer that names no item still refuses the
  plan, naming the criterion. An item that lists a criterion in its verification but forgot to
  claim it is now credited with it rather than re-asked. Every other rule (missing files,
  dependency order) re-asks as it did.
* **The local DECOMPOSE prompt says an item may verify with a script it creates:** a
  `build.decompose` for a content-import project was rejected seven times because the first item
  verified with `node scripts/import-ministry.js`, a script a later item created. The model's own
  reasoning (in the wire log) was that verification cannot create files, so it "must assume the
  script exists", and it never planned the script in the item that ran it. The prompt now says an
  item is work an engine performs, that its verification runs after that work, that a script it
  creates and lists in `files_touched_hint` counts, and that no item may run a file only a later
  item creates. It also tells the model to list each path once (one attempt repeated the same
  four paths 504 times).
* **A work item that is waiting for what it builds on no longer counts as an engine selection:**
  the wait was decided after an engine was chosen, so every poll of a waiting dependent added one
  to that engine's selection count (and so to the rotation's bookkeeping) with no session behind
  it, and the 60-second retry left an item idle for up to a minute after its dependency had
  integrated. The wait is now decided before an engine is chosen, and it polls every five seconds.
* **A model's JSON object written as a string is read as the object, not re-asked:** gpt-oss in JSON
  mode wrote the second item of a two-item work plan as a string holding the whole item, encoded a
  second time with every quote escaped. The plan was otherwise sound, but the schema check named
  `$.items[1] must be of JSON type object, got string` and the whole plan was regenerated, a second
  model call and minutes on a local model. Parsing that string gives exactly the object that was
  meant, so every sovereign producer (the interview questions, the spec, the research summary and
  the work plan) now reads a string as an object where the schema says `object` and the string's
  whole text is a JSON object. Any other string stays, and the check names it as before.
* **A BUILD job's prompt now carries the work, not just its title:** the whole prompt an engine
  got was the item's id and title, generic house rules and the verification commands. A local
  20B model given that spent twenty sessions on one item producing nothing usable, searching the
  repository for what it was meant to build; the spec was nowhere in what it was handed, and the
  `.vibey/context/` it could find held an earlier, unrelated job's spec, because the accepted spec
  is published to the checkout's working tree while a worktree is cut from a commit. The prompt
  is now built from the accepted spec and the item's own payload: the objective and first slice,
  every constraint and non-goal (several name the very files to reuse), this item's acceptance
  criteria in full and no one else's, the files it is expected to write, which earlier items are
  already in its branch, and how to start (read `AGENTS.md`, then the named files). The fan-out
  records each item's criteria and files on its job for this. The router block that vibey writes
  into `AGENTS.md` and its siblings no longer sends the engine to `.vibey/context/` as the
  authority: where it disagrees with the task prompt, the prompt wins. An item without those
  fields, or a project with no accepted spec, gets the prompt it always had.
* **A local BUILD plan is fewer, larger slices, and a dependent item waits for the code it builds
  on:** a real run of a seven-item plan showed two faults. Three of the items (`c4`, `c9`, `c10`)
  had no files to write and only restated checks every item already runs, and the item that ran
  first, `c4`, started before the walking skeleton was integrated, so its worktree was the bare
  base and a local model spent 55 turns searching for routes that were not there. (1) The
  sovereign decomposer now folds an item that touches no file into the dependency it verifies: its
  criteria and checks move there, that item inherits what the folded one waited for, and anything
  that waited on the folded item waits on it instead (an item with no dependency to fold into
  stays for the plan check to name). The prompt says a check is never an item. (2) A dependent `build.implement` job
  now defers, without using an attempt and without touching an engine circuit, until a succeeded
  `build.integrate` job covers each item it builds on, so its branch is cut from the integration
  branch with their code on it. The queue only waited for the dependency's implement job, which
  finishes before its verify and integrate jobs, and those were last in line behind the other
  items.
* **A DESIGN interview stage with nothing left to ask asks nothing:** the sovereign interview
  prompt demanded one to four questions at every stage and the schema and decoder refused an
  empty list, so a model whose intake already stated every decision reasoned for most of a minute
  and invented a filler question (Q13, "add a ministry link to the header?", after the decisions
  had ruled it out). The prompt now says to ask none when the ledger already settles the stage
  and never to ask to fill one, and an empty list is accepted. The ledger records the stage as
  settled (a new `StageSettled` event, published with its stage and cycle only) so it is not
  asked again on every replay, and the interview goes on to the next stage with no gate.
* **A long local session no longer degrades into giving up:** the first section of a real build
  ran past 100 turns with ninety thousand tokens of its own history in every request, and by then
  the model was importing functions that did not exist, calling a file it had written itself
  "corrupted", writing "Cannot finish." into a file and running `echo done`. Two things changed
  in `qwenloop` (which drives gptossloop and qwenloop). Once the conversation passes about
  24,000 estimated tokens, the older turns are replaced by a deterministic summary of what the
  session did (files written, edited and read, the last commands and how they ended) while the
  plan and the newest messages stay, and `context.renewed` is recorded. And a session that has
  made no tool call it had not made in its last twenty calls for eight turns in a row now fails
  as `stalled` instead of spending the rest of its turns, judged on the calls and not on what the
  model says. The work brief also now tells the engine to find and read the closest existing
  code before writing, to import only what exists, and to stop and say what is missing rather
  than write placeholders. Both limits are `run()` arguments (`context_renewal_tokens`,
  `max_stalled_turns`; 0 turns each off).
* **A job no engine can take now says why:** a worker that could not place a job deferred it
  with "No engines meet requirements for project ..." and nothing else, so an engine that was not
  conformant, a login check gone stale, an open circuit, the engine a retry must rotate away from
  and an engine left out of `--engines` all read the same, and a job could be deferred every five
  minutes for an hour with no way to tell which. The message now lists each engine and the rule
  that turned it down, names an engine the worker may use but has no health record for yet, and
  says so when no engine has one. The rules are the ones that already decided eligibility; only
  the explanation is new.
* **A BUILD retry that must change engine no longer defers for ever on a pool with only one:**
  from the third attempt a BUILD job escalates its effort (low to standard, then to high), and an
  escalated retry is required to rotate away from the engine that just failed. On a pool with no
  other engine that excluded the only candidate, selection found nobody, and the job was deferred
  every five minutes with no park, no failure and nothing on the ledger (a one-engine local pool
  did exactly that on its third attempt, with `gptossloop: excluded for this attempt (a retry that
  must rotate away)` the only trace). The rotation now applies only when another engine remains
  after the exclusions; otherwise the retry still escalates its effort and stays on the engine it
  has, as a same-tier retry does. An unknown pool keeps the rotation absolute, and a pool with a
  second engine rotates as before. The same rule `build.verify` already had for reviewer
  independence.
* **A plan can no longer verify a TypeScript file with pytest, and a Node repository gets Node
  house rules:** the planner for a Next.js repository wrote `pytest -q
  tests/__tests__/ministry.test.ts`, which cannot pass, and the plan check (which only looks for
  files nothing provides) accepted it. The engine was then told to "keep every test under tests/"
  and spent all sixteen turns of its first item searching for a directory the repository does not
  have, writing no code. Decompose now rejects, and re-asks with the file named, a pytest command
  pointed at a `.ts`, `.tsx`, `.js`, `.jsx`, `.mjs` or `.cjs` file. The house rules given to every
  implement session now follow the checkout: a `package.json` with no `pyproject.toml` gets
  rules that put tests in the repository's own `__tests__` directories and run its npm scripts;
  everything else sees the unchanged Python rules.
* **How many work items a plan has follows the spec, not a number:** a local DECOMPOSE is no
  longer told how many items to make, nor re-asked for an item it made too large. The prompt now
  says there is no target count: keep work that belongs together in one item (routes, data, tests
  and docs for one feature), split where the work really divides (a different concern or layer,
  something that must exist before the next piece can be built or checked, or more than one
  engine session can finish), never split only to make items smaller and never merge dependent
  pieces to make fewer. What is still checked is what makes a plan unsound: every criterion
  claimed, dependencies listed first, files that exist or are planned, no item that writes no
  file, and verification that can run (no pytest on a TypeScript file).
* **`[publish]` in `vibey.toml` now reaches the project:** `vibey new` copies only an allow-list
  of runtime tables from `vibey.toml` into the project's stored config, and `publish` was not on
  it, so a `[publish] mode = "interview"` was silently dropped and a finished project never
  published. `publish` is on the list, and a `[publish]` table that is wrong (`mode = "sometimes"`)
  is refused when the project is created, not when it finishes.
* **sovereign runner:** the job container now sits on a Docker network with no route out, and
  its only way out is an egress gate (`[runners] egress_gate`, on by default). The gate
  forwards four model-server requests (version, tags, models, chat completions) and tunnels
  HTTPS to a short list of hosts (`egress_allow`: GitHub and its artifact stores, PyPI), to
  globally routable addresses only. Before, `--add-host host-gateway` exposed every port on
  the host to a job's shell, and the host's Postgres and RabbitMQ accepted connections from
  inside the container. `vibey-gh runner install` renders the gate (`egress/`), the network and
  the proxy settings; `runner check` reports drift in them. Turning the gate off is a declared,
  documented choice, and the backlog prompt that runs on the host refuses to run without it.
* **sovereign runner:** `runner install --load` no longer fails with `launchctl bootstrap failed
  (exit 5)` when it replaces a running supervisor. `launchctl bootout` returns while launchd is
  still stopping the old service, so the load landed in that window. The installer now waits for
  the label to disappear, then retries a load that still answers 5, both bounded by the new
  `[runners] launchd_settle_seconds` (default 60; 0 tries once). Any other refusal is still
  reported at once.
* **`vibey design accept --spec-json` keeps the research gaps:** an imported spec was built
  without `research_gaps`, so editing a synthesized spec and importing it silently dropped the
  "Research not performed" section, although the field exists so that "the spec states every
  gap". The loader now reads an optional `research_gaps` list of `{topic, reason}`, refusing a
  gap with no topic or no reason, and the documented shape says to keep them when editing.

### From 4.3.0 (2026-10-08)

#### Features

* **skills:** two new vibey-skills plugins built from research guides: `patents-trademarks-copyrights` (seven skills:
  filing and maintaining US trademarks, copyrights and patents for software, from clearance and the Registration Portal
  to the Section 101 reality check, ownership, budgets, deadlines and scams) and `debt-consolidation-ramsey-and-entreleadership`
  (six skills: consolidation tools and costs, South Carolina collection law and bankruptcy, Dave Ramsey's Baby Steps and
  EntreLeadership). General information, not legal or financial advice. vibey-skills 2.28.0; 147 plugins, 794 skills.

#### Bug Fixes

* **docs:** the analytics start-up no longer prints its own source at the top of every published page. A comment in
  `analytics.ts` spelled out a closing script tag, which ends an inline script early wherever it appears; the comment
  is reworded and a test now refuses that markup in any asset the release workflow inlines.
* **ledger:** `vibey ledger site` no longer rejects a shard whose records name an engine, phase, kind or
  provenance this release has no member for (e.g. `agyloop`, retired by ADR-0078). The value is kept whole and
  written back unchanged, as vibey#287 already requires of every other reader of those columns.

#### Code Refactoring

* **javascript:** every JavaScript file is now TypeScript (sub-doctrine 9.f, ADR-0088). The site scripts
  (`channel`, `math`), the VS Code panel, the VS Code build and smoke scripts and the krypton app's Babel
  and Metro configuration are written in `.ts`; the `.js` a browser or Expo must load is generated by
  `scripts/typescript_artifacts.py` and checked for drift in CI. The cookie-consent banner and analytics
  start-up that the release workflow wrote as JavaScript strings are now `analytics.ts` and `consent.ts`,
  inlined from compiled assets and configured by `data-` attributes.

#### Documentation

* **docs:** the ledger explorer now lists every project's public, scrubbed ledger (`scripts/explorer_publish.py`,
  configured by `scripts/explorer_publish.toml`) with a searchable project library as its front door, and the
  state key opens the withheld remainder in place: the sealed copy `vibey state sync` keeps on the `vibey-state`
  branch is downloaded, decrypted in the browser and its hash chain recomputed there. Floats are hashed as
  Python wrote them, so records with decimal numbers verify.
* **docs:** the ledger explorer (`/explorer/`), an Etherscan-style view into a published ledger: search, plain-language
  summaries, a bar showing what was published and what was withheld, and a record page whose digest your browser
  recomputes. Static, reads what `vibey ledger site` writes, linked from the home page, the README, three guides
  and the navigation (kept on the published sites by `channel.js`). Authored in TypeScript.
* **docs:** the non-profit demo, the first of the six per-audience demos ADR-0087 owes: a
  worked walk-through of a small team building on a local model, under a spending cap, with a
  record a board can read, and what it does not yet show.

### From 4.2.0 (2026-10-07)

#### Features

* **skills:** three valuation reference packs, each shipping a tested numpy and pandas toolkit
  in the plugin's `scripts/`: `home-valuation` (seven skills: buying and selling a house),
  `car-valuation` (seven: buying and selling a car) and `business-valuation` (nine: company and
  non-profit valuation, buying and selling). vibey-skills 2.23.0; 141 plugins, 768 skills.
* **skills:** `content-engineering-pipeline` (six skills): a sequential 14-phase method from a
  falsifiable thesis to a verified book, a novel, a screenplay, an AI-generated hub film with a
  five-spoke campaign, and distribution. It opens by asking each user to state their own
  governing postulates, and dates its vendor, platform and KDP specifics as volatile.
  vibey-skills 2.24.0; 142 plugins, 774 skills.
* **skills:** `consumer-bankruptcy` (one skill): Chapter 7 in South Carolina — the means test
  and its six-month look-back, costs and fee waivers, how attorneys are paid, the timeline and
  the automatic stay, surrendering a house or car, SC exemptions, what is not discharged and what
  to avoid before filing. Dollar figures dated October 2026; a research reference, not legal
  advice. vibey-skills 2.25.0; 143 plugins, 775 skills.
* **skills:** two new plugins and two new skills in existing ones. `neurodiversity-at-work`
  (two skills): `nd-workplace-communication-scripts` — low-ambiguity workplace scripts,
  preference questions, a How I Work one-pager and a weekly burnout self-check — and
  `nd-accommodation-and-disclosure` — the evidence on disclosure, JAN's accommodation menu, the
  US ADA process, a staged disclosure ladder, letters and interview accommodations.
  `christian-pastoral-care` (one skill): `faith-integrated-self-compassion` — an evangelical
  theology of grace, shame and identity in Christ, spiritual disciplines adapted for
  neurodivergent believers and the clinical evidence for religiously adapted self-compassion,
  alongside professional care. `psych-twice-exceptional-adults` joins
  `psychology-sociology-cultural-sciences` as Part 6 (§30–§42), and `confidential-ai-inference`
  joins `security-principles`. Educational and pastoral, not medical, legal or clinical advice.
  vibey-skills 2.26.0; 145 plugins, 780 skills.
* **daily lanes:** the backlog killer runs every 90 minutes instead of once a day, sixteen
  runs a day from two interleaved three-hourly schedules. Its pick rotates through the ranked
  window by 90-minute slot rather than by date, so the day's runs no longer all choose the same
  issue. The interval is `[backlog_killer] interval_minutes` in `scripts/daily_lanes.toml`, and
  a test fails if the workflow's schedules stop firing once per declared interval (ADR-0083,
  amended).
* **skills:** `journal-publishability-criteria`, in the `writing-craft` plugin: what makes
  an article publishable in an academic journal, from the editor's desk-rejection screen
  and what reviewers judge to EQUATOR reporting guidelines, ICMJE authorship, COPE
  originality, generative-AI disclosure, TOP 2025 open-science statements and
  predatory-journal checks, with a pre-submission checklist. The skill is applied to
  `docs/paper.md` before every publication of the research paper or an update to it, and
  the checklist's answers are recorded on the pull request.
* **paper:** `scripts/paper_publishability.py` judges `docs/paper.md` and `CITATION.cff` against
  the mechanical half of the `journal-publishability-criteria` skill -- a contribution statement,
  the abstract's length, the four declarations, an AI disclosure that names its tools and no AI
  author, a citation record that agrees with the paper, references with a year and a locator, a
  named evidence cutoff, no pending markers, no self-promotion, located registrations and
  complete intervals -- with every threshold, heading, phrase and path declared in
  `scripts/paper_publishability.toml`, and prints the reviewer's rubric for the judgment half
  beside the rows. `report` prints the evaluation and `check` exits 1 naming each failure and
  its line. It gates every pull request (`tests/meta/test_paper_publishability.py`) and every
  publication (`release-surfaces.yml`, as the `[documentation] paper_gate` the repository
  declares), and the review lane now loads `writing-craft@vibey-skills` and applies the rubric
  to any change to the paper.
* **cli:** `vibey state sync` keeps this database and a sealed copy of it on the
  repository's `vibey-state` branch the same, in both directions. The merge is three-way
  against the commit last synced, with a declared conflict rule per table, and the ledger
  is never resolved by a rule. The copy is encrypted with AES-256-GCM, and the branch moves
  only by compare-and-swap. A second sync straight after a first writes nothing.
  `vibey state status`, `export`, `import`, `forget` and `key` go with it, configured by
  `VIBEY_STATE_*`. `[supervisor] state_sync = true` keeps it running with its own
  environment file. With a `VIBEY_STATE_KEY` secret and no declared database, `vibey -w`
  restores the state before the command and syncs the run's changes back. The hub never
  offers it (ADR-0086).
* **ci:** any GitHub workflow can open the synced state with the composite action
  `.github/actions/vibey-state` (`open`, then `close`), and write it back through the
  reusable `.github/workflows/vibey-state-write.yml`, whose one job alone holds
  `contents: write`. A private repository may always; a public one only when
  `.github/vibey-state.toml` declares `[state] public = true`, because whatever a workflow
  prints from the decrypted state is then public. This repository declares it (ADR-0086).
* **cli:** `vibey -w <command>` (`--workflows`) runs the command on the repository's
  GitHub-hosted runners through `.github/workflows/vibey-remote.yml`. It prints what the
  command printed there and exits with its code. The hub offers the same path at
  `POST /api/v1/workflows/runs` and `GET /api/v1/workflows/runs/{request_id}`, under the new
  deny-by-default `workflows` scope, and refuses commands that reach what the hub never
  offers (ADR-0085).

#### Bug Fixes

* **docs:** the backlog and documentation continuation pages no longer print their
  `description:` front matter as text. Each unquoted description held a second colon, which
  YAML refuses, so the site showed the block instead of reading it. Both are quoted, and
  `tests/meta/test_docs_front_matter.py` now parses every page's front matter.
* **docs:** code on the documentation site no longer prints pale text on a pale band. The
  site paints code blocks dark but kept the light highlight.js theme's token backgrounds, so a
  block highlight.js read as a diff (lines starting "- ") showed pale pink text on pale pink,
  as in the self-hosted surfaces topology. Token backgrounds are now transparent everywhere,
  and that diagram is marked as plain text.
* **hub:** `GET /api/v1/workflows/runs/{request_id}` no longer hands a run's output to any
  device that holds the `workflows` scope. The hub now mints each request id bound to the
  principal that started the run, as a nonce and an HMAC tag under a 32-byte key kept
  owner-only in its state directory (`run.key`). A device reads back only its own runs. Any
  other id gets the 404 an unknown run gets, and the forge is never asked. The host still
  reads any run (ADR-0085).

#### Documentation

* **paper:** the convergence loop figure delivers converging work to "Deliver" rather than "to
  the nucleus", the last trace of the atom metaphor the paper otherwise removed.
* **paper:** the research paper is restructured after an external review. The ledger
  invariant (with what the database does and does not enforce), the no-loss handoff gate,
  the capacity taxonomy and exact-head evaluation with its production counterexample now
  lead; the onion, the queue, the six-phase gates, the engine environment, the derived
  priority lane and the reviewer-binding checks follow as supporting mechanisms; the
  throughput result is stated as a single-slot saturation curve on one machine rather than
  a regularity; the Biodigitology section and its four figures are removed and
  Convergence-Driven Development stays only as a scoreboard in a short Discussion; a
  Comparison with alternatives (a session runner that keeps its transcript as truth, an
  outbox plus a workflow engine, a CI ruleset plus a human approval) says what differs in
  kind and that no controlled head-to-head has been run; an executive summary anchors every
  section, and every section closes in plain words; a Declarations section states data and
  code availability, the use of generative AI, authorship, funding and competing interests,
  and reporting guidelines and registrations; and the operational record from 3.0.0 onward
  moves to an appendix. The family-tree and engine-pool figures no longer draw the engines
  ADR-0078 retired. The prose falls from about 36,000 words to about 21,000, and the PDF from 55 pages to 38.
* **paper:** the comparison table and the Linux requirements table fit the page width; both
  were a few points wider than the text block. The rendered paper now has no line running into
  the margin.

### From 4.1.0 (2026-10-05)

### From 4.0.0 (2026-10-03)

#### BREAKING CHANGES

- **Engines:** `cursorloop` and `agyloop` are retired and deleted with their runners, console
  scripts and vendor SDK dependencies (ADR-0078, #1376); the paid loop is `claudeloop` and
  `codexloop`. A `vibey.toml`, `--engines` allow-list, `engine_environment` or
  `VibeyProject.spec.engines` that still names either is refused with an error naming
  ADR-0078 -- remove the name. Ledger rows, health rows and rotation cursors that name them
  stay valid history and keep loading.

#### Features

- **Hybrid engine dispatch (ADR-0079):** paid engines can now run in tandem with the sovereign ones. `[engines] mode` chooses `singleton` (today's selection, exactly), `hybrid` (local engines fill their declared `[engines.slots]` first; a paid engine takes a BUILD job only once every eligible local slot is occupied, the job has waited `overflow_after_seconds`, and the project's `paid_daily_cap` for the UTC day is not yet reached) or `auto`, the default, which picks between them from a measurement of local-slot contention recorded on the ledger and falls back to `singleton` when that measurement is missing, stale, invalid or failed. Every overflow is an append-only `EngineOverflowSelected` event saying why; every hold for a local slot is an `EngineSlotWaitStarted` event; every measurement is an `EngineDispatchMeasured` event. The cap is counted from the ledger under the project row's lock, so it holds across restarts and workers. `VIBEY_ENGINES_MODE`, `VIBEY_ENGINES_OVERFLOW_AFTER_SECONDS` and `VIBEY_ENGINES_PAID_DAILY_CAP` override the file. Sub-doctrine 8.a gains the narrow overflow clause this needs, drafted for the operator's ratifying merge.
* **install:** `scripts/install.sh` installs vibey in one command, repairs it when run again, and copies the whole codebase with `--from-source`; `scripts/uninstall-krypton.sh` removes every krypton interface (the `krypton` command, the editor extension, krypton desktop's Flatpak, Ubuntu and macOS forms) after showing what it would remove, never escalates, and never touches vibey-engine's core, which is never uninstalled (sub-doctrine 10.m, ADR-0082).

#### Bug Fixes

- **Backlog loop:** the hourly cleanup compares an issue against the verdict it posted most
  recently, not the first one it ever posted. While a changed verdict waited for its
  expectations commit, the loop had re-posted the same status report every hour (#1204 got six
  identical copies between 2026-09-27 and 2026-09-29). The guard now has tests.

### From 3.4.0 (2026-10-02)

#### Features

- **krypton desktop:** pairs with a hub by its code, the half of ADR-0068's pairing the desktop lacked. On the Devices page, type the 6-digit code `vibey hub pair` shows (for a hub krypton found, whose advertised certificate it shows for you to compare) or paste the whole `vibey-pair://` address. krypton claims it from `POST /api/v1/pairing/claim`, pins the hub's certificate fingerprint (any other certificate is refused before the code is sent), keeps the device key owner-only (mode 0600) beside its settings, and from then on signs every request with it as the hub's `DeviceAuthenticator` checks. A wrong, spent or expired code, pairing not enabled, too many attempts, no hub answering and a certificate mismatch are each said plainly. The "cannot pair devices yet" message is gone.
- **krypton app:** each identity names the Expo account that owns its EAS project (`owner`, from `easOwner` in `src/core/identities.json`), which `eas init` asks for and cannot write into a dynamic `app.config.ts` itself.
- **krypton app:** the stable identity carries its EAS project id (`extra.eas.projectId`, from `src/core/identities.json`), which `eas init` cannot write into a dynamic `app.config.ts` itself. Nightly has its own slug (`krypton-nightly`) and carries none until it has its own EAS project, so its config omits the key rather than naming the wrong project.
- **krypton desktop:** now built for macOS (Apple silicon). Every release attaches `krypton-desktop-<version>-macos-arm64.dmg`: a self-contained `krypton.app` that carries its own GTK 4 runtime and needs no Homebrew. It is made by `scripts/macos_app_bundle.py`, finds hubs on the network over Bonjour, and is ad-hoc signed until the Developer ID secrets are set. Once they are, the release signs and notarises it. CI's `desktop` job gains a macOS cell that builds, tests, bundles and launches it. Intel Macs are not supported: Homebrew no longer bottles the GTK 4 stack for them.

#### Bug Fixes

- **Documentation deep scan:** reads fenced code blocks the way CommonMark does instead of
  counting backticks, which had failed the scan every night since 2026-09-28 on a correct file.
  It now names every Markdown file whose fence really never closes.
- **Context microslices:** the converter (`src/vibey_tools/skills/tools/slice_markdown.py`) no
  longer splits a document at a `## ` line inside fenced code. Four skills that show a heading
  inside a code block had been cut mid-fence into eight slices that opened a block they never
  closed. Their slice sets are regenerated, and the deep scan now finds no unclosed fence.
- **krypton app:** `clients/app/eas.json` no longer carries a `"$comment"` key, which EAS's strict schema rejected (`eas init` failed with `"$comment" is not allowed`); the note now lives in the app's README.
- **krypton app:** the EAS projects are owned by the Expo organisation `the-vibey-project`, not a personal account; `easOwner` now says so, so `eas credentials` no longer refuses the project. The nightly identity is linked to its own EAS project (`@the-vibey-project/krypton-nightly`), since EAS links a project id to one slug.
- **krypton app (iOS):** EAS keeps the build number (`appVersionSource: "remote"`), so `autoIncrement` works with the dynamic `app.config.ts`. With `"local"`, EAS must write the incremented number back into the app config, which it cannot do for a dynamic config, and the release's iOS build stopped with `autoIncrement option is not supported when using app.config.js` (release-binaries dry run 36973159467, after the credentials had loaded).
- **Delivery estimate:** the hourly issue triage no longer fails on a transient GitHub error. A
  `504 Gateway Timeout` or GraphQL "Something went wrong" on one label edit is asked again, up to
  three times with backoff (`[forge_retry]` in `.vibey-gh.toml`); any other error still fails the
  job, as it did.
- **Release:** a change to the client apps (`clients/`) now derives a patch release. Since every release attaches the clients' binaries (#1317), a client-only change is releasable; before, it derived "nothing to release", so no version, no Release run and no binaries.

#### Documentation

- **Paper and documentation for 3.4.0:** the paper reads the 3.3.0 release as evidence (eighteen assets, eleven client files each matching its checksum and carrying a per-file provenance attestation, `vibey-engine` 3.3.0 with all twelve console scripts, and the first Open VSX listing of the VS Code extension) and states what 3.4.0 adds: the macOS desktop app, the iOS build signed for the App Store, and a release path a client-only change reaches. Its large-diff study section moves to the study's committed Stage 1 record (#1354): every unforced temperature-1 arm that reached all four screening diffs failed on #1282, by an empty answer or by an answer outside the response grammar, and only the arm that bounds its reasoning and then forces a verdict answered on all four; still mechanism and screening only, and production is unchanged. The autonomy scorecard is re-measured (1 of 11 stages, unchanged). The downloads page now lists the iOS package with its signing and says on what it depends instead of claiming it is not built (`scripts/release_binaries.py`, a new `apple-app-store` signing kind); the system requirements cover the macOS app and the iOS minimum; the README, the VS Code, app and desktop client docs, the expansion runbooks, `docs/project.mmd` and the releasing, quality-gates and engine-adapter skills (all four trees) drop claims 3.3.0 made stale; and the triaged-delivery runbook joins the navigation.

### From 3.3.0 (2026-10-02)

#### Features

* **gates:** a project can let chosen human gates resolve to their own default after
  waiting, and only those. `[human_gates] timeout_defaults` maps a gate kind to minutes;
  the worker's idle sweep answers a gate of a declared kind that has waited that long with
  its stored default, through the same path as `vibey answer`, recorded as `GateAnswered`
  by `gate-timeout`. Nothing times out unless declared: silence is not consent (12.d), and
  some defaults act for you (`deploy_demo_review` defaults to `approve`), so the
  declaration is the consent -- the operator's ruling of 2026-09-30. Only the five kinds
  whose default maps onto their handler's answer can be declared; anything else is refused
  by `vibey new`, and `approval` can never time out. Gate `timeout_at` was stored and
  never read before this; a parked job waited forever.
* **gh:** `vibey-gh advisory-check` replaces `npm audit --audit-level=high` in CI. Every npm
  advisory at high or worse still fails, except one declared in
  `.github/advisory-exceptions.toml`. A declared exception is a reviewed decision that the
  vulnerable code is not reached, and it expires within 30 days (`[advisories]`). Every run
  prints the exceptions it honours. An exception fails the check once it has expired, matches
  nothing, or a patched release replaces it. The file is a protected path. The first exception
  is GHSA-86w9-cpqp-85rv: node-forge <= 1.4.0, with no patched release. It is reached only
  through Expo's developer CLI and is in neither the web nor the Android bundle. It expires on
  2026-10-31.
- **Feature:** the autonomy scorecard. How far vibey is from full autonomy is now a weekly
  measurement, not a paragraph: `scripts/autonomy_scorecard.py` judges each declared stage of
  the delivery loop (DESIGN, BUILD, the paid engines, REVIEW, the pull-request review and its
  trustworthiness, approval, merge, promotion and release, CI, the queue reaching DONE) from
  the forge (`gh`), the review canary (`vibey-gh review-canary status`), the code and the
  local queue (read only), against the thresholds and reasons declared in
  `scripts/autonomy_scorecard.toml`. Each measurement is appended to the digest-chained record
  `docs/architecture/evidence/autonomy-scorecard.jsonl`; a source a run cannot read keeps its
  last values, marked stale with their date, then shows as unknown. The new page
  [How far vibey is from full autonomy](docs/reference/autonomy.md), the README's and the
  landing page's Status summaries and the paper's scorecard table are generated from the
  latest line, `check` fails CI on any drift, and `autonomy-scorecard.yml` refreshes it every
  Thursday through a pull request.
* **gh:** changelog fragments. A pull request no longer edits `CHANGELOG.md`: it adds one new
  file, `changelog.d/<slug>.<type>.md` beside the changelog it belongs to, holding its entry,
  so two open pull requests can no longer conflict over the same `## [Unreleased]` lines --
  which GitHub's mergeability never resolved, because it does not run the `merge=union`
  driver, and which cost repeated re-merges of #1295, #1297, #1298 and #1299 in one night.
  The release commit `vibey-gh promote` makes now folds every fragment in under its type's
  heading, deletes it, and cuts `## [Unreleased]` to `## [x.y.z] (date)`, so a release needs
  no hand step; `vibey-gh changelog assemble` runs the fold alone and is idempotent. The new
  `Changelog fragment` check (`changelog.yml`, `vibey-gh changelog check`) refuses a pull
  request into `develop` that changes shipped code without a fragment (unless labelled
  `no-changelog`, a label the check creates itself), adds a malformed one, or edits an
  unreleased section by hand. Declared by
  `[changelog]`, off by default for adopters; on here, for both this changelog and
  vibey-gh's, and the `merge=union` attribute is gone.
* **health:** a weekly check of the machine vibey and krypton run on, and a forecast of when
  it needs replacing (`scripts/host_health.py`, configured in `scripts/host_health.toml`).
  The probes run on the host itself, from a launchd agent or a systemd user timer that
  `python scripts/host_health.py install` renders. They cannot run in the self-hosted
  runner, a Linux container on the host that sees none of its hardware. Nothing needs
  `sudo`. The probes cover SSD health through smartctl, or the OS's own SMART verdict
  without it, and free space; battery cycles and capacity against design; thermal
  limits; memory, swap and pressure; panic, reset, shutdown-stall and jetsam reports, read
  by name and date only; the sovereign model's weekly generation rate, mined passively
  from the Ollama log; an idle-gated CPU and disk microbenchmark; the OS's vendor support
  date; and vibey's own memory and disk requirements, read from the minimum-specs record.
  Every figure is measured, declared or skipped with its reason. The record is append-only
  JSON lines with a hashed host fingerprint and no serials or host name. Each driver is
  fitted with Theil-Sen and Sen's interval on the slope against its declared threshold.
  The machine's replacement date is the earliest driver's, with its interval and the
  driver that binds; a trend with fewer than four weekly points says "insufficient
  history". Each week lands as a pull request from a clone of its own, carrying any week
  that has not merged yet. `.github/workflows/host-health.yml` keeps one tracking issue
  open while a host goes quiet, a probe goes missing, or a driver nears or passes its
  threshold. `vibey doctor` prints the newest record, its age and the forecast. There is
  a new page, "Host health".
  The probes' tools are declared per platform in `[host_health.tools]`. `install` runs a
  privilege-free install (`brew install smartmontools`) and prints the `sudo` command for
  apt, pacman or dnf instead of running it. The Apple SSD is read without `sudo`. Its
  unreadable error-log page is recorded as skipped with smartctl's own reason. Bytes
  written, writes per power-on hour and bytes written per week are recorded. The primary
  SSD driver is data written against rated endurance; Apple publishes no TBW rating for
  its SSDs, so that driver says so and the forecast falls back to percentage used. A
  declared hypothesis (swap as a possible contributor to SSD writes) is printed as a
  note, never as a finding.
* **health:** the machine vibey runs on has a declared tuning, and every change to it is
  measured. `scripts/host_tuning.toml` declares each setting with its class, the evidence
  behind it, its expected effect, its risk and the weekly figures that judge it; `python
  scripts/host_health.py tune check|plan|apply|undo` reports drift between declared and
  actual, applies only what each item's gate allows (class A always; class B once a merged
  pull request adopts it after the review canary held; class C once the operator approved
  it), journals every prior value so `undo` restores it, and never restarts a service or
  runs sudo. The Ollama environment is set the way each platform supports: `launchctl
  setenv` plus a login agent on macOS, a staged systemd drop-in on Linux; `check` reads the
  model runner's argv to prove a setting reached it. The weekly host-health record gains
  model loads per day and distinct context sizes, a memory budget by process group, disk
  writes per hour since boot with the share that is swap, and the tuning in force.
  `docs/runbooks/host-optimization.md` has the measured budget (on the operator's 24 GiB
  host, swap-outs were 85% of 152 GB/h of SSD writes, and process file writes 1.2%), the
  classified plan, the class-B adoption procedure and the operator's class-C asks.
* **specs:** vibey's system requirements now cover Linux as a matrix: every distribution
  `[minimum_specs.linux]` declares (Ubuntu 24.04 and 26.04 LTS, Arch Linux, Fedora) on each
  declared architecture (x86_64, arm64), each cell measured inside that distribution's own
  container by `python scripts/minimum_specs.py cell`: the repository version behind each
  floor (kernel, Python, PostgreSQL, the desktop libraries), glibc against the newest
  `manylinux` floor of the installed wheels, the closure each package set adds as the
  package manager sizes it, and a cold uv install. The requirements are fitted, not read
  off one point (`scripts/requirements_math.py`): memory against context by least squares,
  M(c) = M0 + k*c, with R^2 and residuals; CPU generation against cores by Amdahl's law,
  with the recommended cores at the closed-form knee of dT/dn and the minimum solved
  against the minimum generation rate; and the append-only ledger's disk as the integral
  of its growth rate over a declared horizon. Thresholds, the headroom factor and the
  horizon are declared in TOML with their reasons. The weekly workflow runs every cell on a
  native GitHub-hosted runner of its architecture and folds them in with `merge --complete`,
  so a cell that reports nothing goes stale with the reason; an emulated cell keeps its
  sizes and refuses its timings; a cell with no image (Arch on arm64) is skipped, saying
  why. The host's weekly run now leaves the Linux figures alone instead of marking them
  stale, sweeps CPU-only generation across thread counts, and measures the database after
  one job. New generated blocks on the requirements page and in the paper.
* **release:** every GitHub Release now carries ready-built files for each user interface
  on each supported platform: krypton desktop as a Flatpak bundle and an Ubuntu 24.04 build
  (x86_64 and arm64), the krypton app as a web bundle and an Android APK (debug-signed, for
  sideloading), krypton for VS Code as a `.vsix`, and the krypton launcher and vibey's CLI
  and TUI as the wheels and sdists PyPI serves, checked against PyPI's digests. A
  `SHA256SUMS` file and a GitHub build-provenance attestation cover them all.
  `release-binaries.yml` runs after a successful Release on main and attaches to the Release
  `github-release.yml` creates, refusing a tag that names another commit; a failed build
  fails that workflow, never the release. The targets are declared in
  `scripts/release_binaries.toml` (one per interface and platform: built, waiting for a
  credential, or unsupported with the reason), the matrix is planned from it at run time,
  and `scripts/release_binaries.py check` fails when the workflow, that file and the new
  downloads page (`docs/guides/downloads.md`) disagree. iOS waits for `EXPO_TOKEN` and EAS
  signing credentials, with one tracking issue open until then; the desktop app is not built
  for macOS, for the reason the page gives. A pull request that changes how binaries are
  built runs every builder as a dry run that writes nothing.
* **gh:** `vibey-gh review-canary` measures whether the sovereign review catches real
  defects. A corpus of diffs against this repository's own code -- 27 with one planted defect
  each, in nine classes, and 14 clean controls -- goes through `local-review` with every
  `[pr_automation.fallback]` setting the pull-request review uses, and recall, the
  false-positive rate (each with a Wilson interval), the no-verdict count and recall per class
  are appended to an append-only ledger, with the model, settings, commit and host. The
  runbook shows the latest measurement; `review-canary.yml` re-measures weekly on the
  sovereign runner and lands it as a pull request; `status` says whether the latest
  measurement meets the declared floor (`[pr_automation.review_canary]`), for the approver
  that will read it. Nothing approves on it yet.

#### Bug Fixes

* **build:** a work item's worktree is removed once its branch integrates cleanly. Every work
  item kept a full checkout under the project for good -- `GitWorktreeManager.remove` existed
  and nothing called it -- so a long-running worker's disk grew without bound. The branch is
  kept; only the checkout goes. A removal that fails never fails the integration (that would
  send clean work round the retry ladder over housekeeping) and is not silent: the job's
  result carries `worktree_removed: false` and the error.
* **engines:** stopping an engine session now ends everything it started. A session ran in
  the worker's own process group and `stop()` terminated only the runner, swallowing any
  error, so a background test server or a shell's children -- paid sessions included --
  kept running after the job had moved on. Each session now leads a process group of its
  own; `stop()` gives the runner `stop_grace_seconds` (2) to exit on its stop file, then
  sends the whole group SIGTERM and, through the shared `ProcessReaper`, SIGKILL with a
  bounded reap, even when the runner itself exited cleanly. Because the group means a
  Ctrl-C of the worker no longer reaches a session, the worker ends every session still
  running on its way out (`LoopProcessAdapter.end_active_sessions`); the job's lease
  expires and another worker replays it.
* **engines:** a worker no longer stops using every paid engine after a day. The selector
  trusts a paid engine's login for `AUTH_TTL` (24 hours), but the login was checked only at
  worker startup or by `vibey doctor`, so a worker left running for a day silently deferred
  all paid-engine work every five minutes, forever. Selection now rechecks a paid engine's
  login once it is past half that life, through `record_preflight`, which refreshes the
  login and never grants or revokes conformance. An engine whose check keeps failing is
  asked at most once every 15 minutes per project. Both intervals are constructor
  parameters of `SelectingEngineProvider`.
* **engines:** a hung engine session no longer wedges its job forever. A BUILD session
  (`build.implement` or `build.verify`) that never ended its tail kept the job's lease alive
  through the worker's heartbeat, so the reaper never reclaimed it and nothing said so.
  Every such session now has a wall-clock limit -- 240 minutes by default, set by
  `[engines] max_run_minutes` or `VIBEY_ENGINE_MAX_RUN_MINUTES`, and never switchable off.
  Past it the engine is stopped (a failed stop is reported in the diagnostics, not
  swallowed) and the job fails as `ENGINE`, naming the engine and the limit, so three in a
  row rotate the retry away and the bounded attempts still end in a park. An engine's own
  `TimeoutError` is never mistaken for the limit.
* **engines:** a worker's shutdown no longer crashes on a session it cannot reap. #1297 made
  the worker end every live engine session on its way out, by awaiting a reap of each one
  in a process-wide registry; an entry registered under another event loop raised
  "Future attached to a different loop" and turned a clean exit into exit 1 (CI's `gates`
  job on develop, 2026-10-01). Shutdown now ends each session on its own: another loop's
  group is killed without being awaited, an entry with no process is reported
  (`engine_session_unreapable`), and a reap that fails is reported
  (`engine_session_end_failed`) while the rest still end. The adapter's tests now start
  and end with the registry empty, which is the leak that exposed it.
* **db:** the role reconciler no longer silently leaves `session_replication_role` grantable.
  The grant lives in `pg_parameter_acl`, one row for the whole cluster, so two reconciles on
  different databases of one cluster race on it (a per-database advisory lock cannot
  serialize them), and the loser's `REVOKE` fails with `tuple concurrently updated`. Every
  `PostgresError` there was swallowed, so the trigger-silencing grant stayed in place without
  a word (CI, PostgreSQL 16, 2026-10-01). Now only a lack of privilege is tolerated (the
  inspector reports it, as documented); a concurrent update is retried with a short backoff,
  up to five attempts; anything else is raised.
- **Database role reconcile:** a replication-role `REVOKE` that loses the cluster-wide `pg_parameter_acl` race with `cache lookup failed for parameter ACL` (the row dropped between lookup and use, seen on PostgreSQL 18 in CI) is now retried like the `tuple concurrently updated/deleted` cases, instead of failing the reconcile.
- **Database role reconcile:** a `REVOKE SET ON PARAMETER session_replication_role` that loses the cluster-wide `pg_parameter_acl` race with `tuple concurrently deleted` is now retried like `tuple concurrently updated`, instead of failing the reconcile (seen on PostgreSQL 16 in CI).
* **gh:** the declared 100% coverage floor reaches the forge, and the "Repository profile"
  workflow goes green again. Every reconcile since #1277 was refused with `Invalid property
  /rules/6: data matches no possible input (HTTP 422)`: vibey-gh sent the `code_coverage`
  rule with `"max_coverage_drop": null`, copied from how GitHub *echoes* an unset threshold,
  but GitHub's rule input types both thresholds as plain numbers (OpenAPI
  `repository-rule-code-coverage`), so the null matched no rule type and the whole ruleset
  PUT failed, leaving the floor off both declared rulesets. An unset threshold is now left
  out of the payload, and a threshold set by hand that nobody declared is still reported as
  drift. `vibey-gh rulesets --dry-run` no longer prints "reconciled" when it applied nothing.
* **gh:** the sovereign review's failures on a large pull request are bounded and named,
  where they were two silent timeouts. PR #1312's
  77-file review gave none: the model was free, read its first part in 145s, then reasoned
  past its 8,192-token reserve until a fixed 600s timeout cut it off, twice. The reserve is
  now the most the model may write (`num_predict`, default 16,384), each request's deadline
  scales with its size at the host's measured rates (`prompt_tokens_per_second`,
  `output_tokens_per_second`), and a review waits, bounded (`slot_wait_seconds`), for the
  model to come free before it is sent -- so a busy model (`model_busy`, retried) is told
  apart from one too slow for its input (`model_timeout`, named and not retried). It does
  not yet bring a large diff to a verdict: up to 2026-10-02 every verdict given under it
  was on a diff reviewed in one request (`docs/paper.md`, *Exact-head evaluation*).

#### Code Refactoring

* **clients:** krypton is spelled lowercase everywhere, the way vibey is: in every app's
  visible text (the desktop's window and messages, the mobile app's permission prompts and
  name), in the hub's OpenAPI summary and `vibey serve --help`, in the documentation, ADR
  titles and CI job names. The desktop's app id follows: `io.github.the_vibey_project.krypton`
  and `io.github.the_vibey_project.krypton.nightly` ("krypton nightly", as the mobile app
  already says), changed now because Flathub freezes an app id at first submission. Code
  identifiers whose language convention wants a capital stay (`KryptonSettings`,
  `KryptonLauncher`, `KryptonLauncherInterface`). The VS Code extension is published as
  `the-vibey-project.krypton` with the krypton atom as its marketplace icon (generated by
  `scripts/design/generate.py --rasters`), and `openvsx.yml` creates the publisher's Open VSX
  namespace before the first publish, tolerating only "already exists".

#### Documentation

* **docs:** outcome guides — six pages under `docs/guides/outcomes/`, each titled as the
  question a practitioner searches for, with a one-sentence answer that is also its meta
  description, the commands, the evidence and the limits: running agents entirely on your
  own hardware, capping and tracing spend, a tamper-evident record, review before merge,
  deployment without holding cloud secrets ("partly, and not yet for production"), and a
  regulated-environment checklist that claims no certification. An index, *What do you want
  to do?*, sits in the nav after the guides and is linked from both first screens.
  ADR-0077 records the shape and `tests/meta/test_outcome_guides.py` checks it, every link
  included.
* **paper:** the research paper is brought current with what landed after #1307. It
  reports why the sovereign review gave no verdict on large diffs (an answer nothing
  capped and a fixed 600 s deadline, with a futile identical retry) and #1316's repair,
  with what it has done since: one small diff passed, and the one large diff it met
  (#1317) ended as a named `done_reason=length` refusal, not a verdict. It adds the stage
  that attaches a build of every client to a GitHub Release (#1317), stated as run only
  dry; the reconciler's replication-role revoke race (#1310, #1314) and the shutdown
  regression (#1309); the VS Code extension's new identifier,
  `the-vibey-project.krypton`, with Open VSX still unpublished (#1312); and how much of
  the Linux requirements matrix (#1313) was actually measured at its seed. The forge's
  record of who merged is extended to #1319.
* **paper:** the research paper is checked claim by claim against `develop` at `4acb9be5c`,
  and every stale or wrong claim the check found is corrected: the gate-soundness invariant
  now admits #1299's declared timeouts, a lease is said to bound a crash and not a hang,
  the fit record's revision is checked only when named, the engine-pool figure's handoff
  path is the wind-down's and not the capacity rejection's, and the storm, release-tag and
  forecast captions come from the generator in their corrected form. A new section reports
  the 2026-09-30 autonomy scan: who merged into `develop` and how, seven defects and their
  repairs (#1294 to #1299), the merge-train incident #1301 fixed, and a measurement of the
  sovereign reviewer with and without the files it judges (#1303). Its records are tracked
  under `docs/architecture/evidence/`
  ([#1307](https://github.com/the-vibey-project/vibey/pull/1307)).
* **paper:** the final pass for 3.3.0 brings the research paper current with everything
  merged after #1324, up to `ca9e47452` (#1341). It reports the review canary's first
  measurement of the sovereign reviewer's recall (18 of 25 planted defects caught, Wilson
  95% 0.524 to 0.857; 0 of 14 controls blocked), with the two misses passed while the
  reviewer's own summary named the defect; the large-diff study, as what it is, in
  progress (mechanism and screening only, on one diff), with its contention audit and the
  two records it voided, and production unchanged; the
  lane's record under #1316 (every verdict on a diff reviewed in one request) and the one
  four-part verdict before it (#1307); the host's weekly health record and its measured
  memory budget (about 49 GiB of demand on 24 GiB, swap-outs about 85% of SSD writes); the
  revoke race's third message and its cause in the tests; the KEDA contract, the Arch
  mirror fallback, the declared and expiring advisory exceptions, and the push-gate tests'
  isolation; and the forge's record of who merged, extended to #1341. The paper's history
  figures stay pinned at `d4c4e1f8`. The root changelog fragment for #1316 no longer says
  that the review reaches a verdict on a large pull request. The README and the
  documentation home link the host-health and host-optimization pages, and the sovereign
  review runbook says what the canary does not measure.
* **gh:** the review canary's first measurement is recorded: on the operator's host,
  `gpt-oss:20b` at default think with every `[pr_automation.fallback]` setting, the sovereign
  review caught 18 of 25 planted defects that reached a verdict (95% Wilson 52.4–85.7%) and
  blocked none of 14 controls (0.0–21.5%); 2 of 41 reviews timed out. A measurement whose
  reviews were resumed from a work file now says so, and when they ran.

#### Miscellaneous Chores

- **Repository hygiene:** the krypton app's generated coverage report (`clients/app/coverage/`, committed by accident with 3.0.0) is no longer tracked, and `clients/*/coverage/` is ignored like `packages/*/coverage/`.

### From 3.2.0 (2026-09-30)

#### Features

* **skills:** two reference packs rendered from research documents, verbatim by line range with
  every source line and figure accounted for: `biblical-languages-texts-archaeology-and-history`
  (nine skills) and `physical-security-self-defense-and-firearms` (eight). vibey-skills 2.22.0;
  138 plugins, 745 skills ([#1281](https://github.com/the-vibey-project/vibey/pull/1281)).

* **gh:** declared coverage floors. `[rulesets.integration]` and `[rulesets.release]` take
  `minimum_coverage` and `max_coverage_drop` (numbers 0-100, absent by default, which sends
  no rule); declaring either renders GitHub's `code_coverage` rule, the unset one as null,
  and `vibey-gh rulesets --check` reports a declared floor missing live, a live one that
  differs, or one nobody declared. A non-number is a `TypeError` at load. This repository
  now declares `minimum_coverage = 100` on both branches, moving the floor out of the
  hand-made `develop` and `main` rulesets so the operator can delete them without losing
  it.

#### Bug Fixes

* **deps:** virtualenv 21.14.1 for PYSEC-2026-4011, -4012, -4013 and -4014 (21.7.4 is affected;
  the last fix is 21.7.13). virtualenv reaches the lock only through `pre-commit` in the `dev`
  extras, so no shipped package carried it; the lock is upgraded for that one package and
  `pip-audit` reports no known vulnerabilities.

* **gh:** the research paper's tables and its theorem-with-proof fence render on the
  documentation site instead of printing as LaTeX. `math.js` reads a fence as its run of
  environments and converts it only when every one is understood, turns a `table`/`table*`
  into a numbered HTML table with its caption, header row and column alignment, labels a
  titled proof by its title, and escapes display math before it reaches the page. All 75 of the
  paper's fences now convert (was 72); the 72 already converted are byte-identical
  ([#1286](https://github.com/the-vibey-project/vibey/pull/1286)).
* **deps:** urllib3 2.8.0 for CVE-2026-97687, CVE-2026-97688 and CVE-2026-97689 (2.7.0 is
  affected). The lock carries 2.8.0 and every declared floor — the root manifest's two and
  vibey-bootstrap's, which lists the advisory ids — is raised to `>=2.8.0`, so a fresh install
  cannot resolve an affected version; `pip-audit` reports no known vulnerabilities.

* **gh:** the sovereign review no longer gives up on a pull request that adds a large file.
  On the 3.1.0 promotion (head fa3b391703ff) `vibey-gh local-review` gave no verdict: the
  new `scripts/minimum_specs.py` was one `@@ -0,0 +1,N @@` hunk of 136,308 characters with
  its header, larger than the 100,852 one part could carry, and a hunk is never cut, so the
  gate asked a human. A hunk that only adds lines is now split between lines into pieces,
  each with the file header, a synthesized `@@` header numbering its own new-side lines,
  and a label saying it is piece k of m of one added hunk. Each piece is a part held to
  every existing guard, pieces past `max_chunks` are refused naming the split file, and a
  pass still needs every part to pass at the one head reviewed. A hunk with context or
  removed lines is never split, and a line too long for a part alone is still refused.
  `[pr_automation.fallback] split_added_hunks` (default `true`) declares it, and
  `pr-review.yml` passes it as `--split-added-hunks`.

* **db:** abandoning a project now lets its checkout go. `project_repo_uniq` made
  `repo_path` unique across every project, so an abandoned project held its checkout for
  ever: live on #963 the approved retry's `vibey new --repo .../triaged-963` failed twice
  with a raw `UniqueViolationError`. Migration `0021_project_repo_live_uniq` replaces it
  with a partial unique index on every phase but `abandoned` (terminal, so it never
  becomes live again); `done` still holds its checkout. `vibey new` on a checkout a live
  project holds is refused as `CheckoutHeld` -- one `Error:` line naming the holder's id
  and phase, a hint naming `vibey abandon`, exit 3 -- never a traceback. Abandoned rows
  stay, readable by id; `get_latest` now breaks a `created_at` tie by id, as `list_all`
  does ([#963](https://github.com/the-vibey-project/vibey/issues/963)).

* **phase:** a project still in `intake` can be abandoned. The phase machine had no
  `INTAKE -> ABANDONED` edge, so `vibey abandon` refused (exit 3) a project whose dispatch
  never reached DESIGN, and it held the triaged-delivery slot with no way out. The edge is
  added, unguarded like every other move into abandoned, so every phase short of done can
  now be abandoned: its jobs are cancelled, its gates withdrawn, and one
  `PhaseTransitioned` from intake to abandoned is recorded.

* **chart:** the KEDA scaler no longer counts ready jobs of an abandoned project. `vibey
  abandon` made them unclaimable, but the ScaledObject's claimable-work query still counted
  them, so a follow-up job a still-running handler enqueued after the abandonment could scale
  a worker up for work that will never run. The query now carries the claim's own
  abandoned-project exclusion, and `tests/infrastructure/db/test_keda_scaler_query.py` pins
  every `NOT EXISTS` of `JobRepository`'s claim condition word for word into both KEDA
  goldens, and checks that a scaler bound to an abandoned project counts nothing.

#### Documentation

* **paper:** the research paper brought current for 3.2.0 after a claim-by-claim audit against
  the code (about 560 claims confirmed current, about 90 corrected). The history figures are
  pinned at d4c4e1f8, held by tag `paper-figures/3.2.0` so the rebase promotion cannot orphan
  them, with the fall in commit counts explained (the 3.0.0 cycle was squash-merged, #1244).
  The convergence theorem is restated as *bounded repair*: the budget refill is the automatic
  `self-heal`, bounded by `branch_sync.max_self_heals` (default 2), and the one case the bound
  does not cover — a lineage whose findings are all from the sovereign lane — is stated as a
  limitation. The trust-separation account names the token the merge train and repair share,
  and the delegated approver (12.f) as the fourth principal. The six-phase machine gains INTAKE
  and ABANDONED; the atlas gains the 3.1.0 and 3.2.0 changes; stale counts, a wrong
  sub-doctrine citation and a citation to an evidence file that never existed are corrected.
  `storm-evidence.py` counts a lane line that ends at its issue number (49 starts, not 48), and
  its end pattern no longer shares a name with the paper's closing marker.

* **readme:** a first screen written for the newcomer: the problem, a one-sentence definition,
  five proof points each linked to the test or record behind it, a two-line try-it, a
  first-hour path from clone to pull request, an architecture view with its text equivalent,
  and questions people ask. A case study, *How vibey survives a crashed agent*. A generated
  `llms.txt` held to the nav by `--check`; per-page descriptions; package, citation and
  repository metadata as code. `tests/meta/test_first_screen.py` and
  `test_published_figures.py` keep the first screen's links landing and its figures equal to
  the tests they quote. ADR-0076 ([#1282](https://github.com/the-vibey-project/vibey/pull/1282)).
* **canon:** sub-doctrine 7.e, *the open door*, ratified by merge: every public surface is
  written for the newcomer first, one step from a first contribution, and evidenced. Under
  constitution Article V.4 this ratification supersedes every earlier release of the code,
  which is to be yanked ([#1283](https://github.com/the-vibey-project/vibey/pull/1283)).

### From 3.1.0 (2026-09-30)

#### Features

* **specs:** rolling minimum system requirements, re-measured weekly.
  `scripts/minimum_specs.py` (configured in `scripts/minimum_specs.toml`) has four
  subcommands. `measure` probes the host: the Python floor on each candidate interpreter;
  cold installs of this checkout's `vibey-engine`, `[hub]` and `krypton-app` wheels, with
  their downloads and sizes; PostgreSQL against the declared floor, on a scratch database
  it creates and drops; model sizes from the registry; `gpt-oss:20b` memory against context
  from llama-server's own accounting, with GPU and CPU-only throughput, only when an idle
  gate says the host is quiet; and CLI, hub and launcher memory. `derive` computes the
  requirements from those inputs, recording the formula and every input. `render` writes
  them into GENERATED blocks in the new `docs/reference/system-requirements.md` and in a
  table in the paper. `check` fails when either the derivations or the tables disagree with
  the committed record (`docs/architecture/evidence/minimum-specs.json`); CI runs it. Each
  figure is measured, declared, derived, stale or skipped. A figure that could not be
  re-measured keeps its last value and is shown as stale since its date, with the reason;
  it is never reused silently. The record is seeded from the 2026-09-29/30 software,
  network and hardware passes on an Apple M5 with 24 GiB: 24 GB minimum and 32 GB
  recommended memory (derived from measured model memory against context); a 16 GB Mac is
  insufficient (derived); CPU only is enough for DESIGN, not for BUILD; 20 GB minimum and
  50 GB recommended free disk; no internet at runtime on the sovereign path. The weekly
  workflow `minimum-specs.yml` measures on the self-hosted runner, with no write token
  there, and opens a `chore(specs)` pull request from a hosted runner.

* **cli:** `vibey abandon PROJECT_ID --reason TEXT [--by NAME] [--json] [--dry-run]` --
  the operator's clean exit for a project that is not going to finish. Found live on
  2026-09-29: project 9692abab sat in BUILD on a foreign spec with no way to stop it, and
  the triaged-delivery bridge holds its one slot until a dispatched project is done or
  abandoned, so one bad project blocked the whole backlog. In one transaction under a lock
  on the project's row, every open gate is withdrawn (never deleted: the row records the
  withdrawal, and a later answer is refused), every unsettled job is cancelled with its
  lease cleared, and the project moves into abandoned through the phase machine's own
  guard -- recorded as one `PhaseTransitioned` carrying the reason, `by`, `account` and the
  ids of every job and gate it stopped, plus a new trusted `GateWithdrawn` event per gate
  (withheld from ledger publication). Abandoning twice changes nothing and exits 0; a done
  project is refused; `--dry-run` lists what would stop and writes nothing. The claim no
  longer hands out a job of an abandoned project, so a follow-up a still-running handler
  enqueues afterwards never runs.

* **design:** DESIGN research can proceed without a person when no evidence can be had --
  never by fabricating. Observed live on 2026-09-29 (project 9692abab, issue #998): every
  delivery on the sovereign provider parked at a `research_evidence` gate in DESIGN,
  whatever its size, because a local model has no web access and rightly refuses to invent
  a source. The new `[design.research] on_unavailable` key (`VIBEY_DESIGN_RESEARCH_ON_UNAVAILABLE`)
  keeps `gate` as the default -- absence of evidence waits for a person, as before -- and
  adds `record_gap`: the topic becomes a typed `ResearchGap` (topic and reason, no source),
  written as a trusted `ResearchGapRecorded` ledger event, and synthesis states every gap
  of the cycle in the spec, from the ledger rather than the model -- `spec.md` ends with a
  **Research not performed** section and `open-items.md` lists them -- so REVIEW and a
  person see the gap. Evidence that exists is still used, and supplied evidence that cannot
  be attributed still parks for a person under either policy. A malformed value is refused
  at load. The triaged-delivery bridge opts its worker in only with `--record-research-gaps`
  (`VIBEY_TRIAGED_DELIVERY_RECORD_RESEARCH_GAPS=1`), off by default, and records that it did.

* **gh:** `[unattended_approval] live_switch_required` (default `true`, unchanged). Set to
  `false`, the declared `enabled = true` is the delegated approver's grant and the repository
  variable `VIBEY_UNATTENDED_APPROVAL` becomes withdrawal only: unset or `on` leaves the grant
  standing, any other value withdraws it at once, and an unreadable or malformed variable
  still refuses (12.f: granting declared and reviewed, withdrawal immediate).

* **review:** the PR review gate now reaches a verdict at scale. A diff too large for one
  request to the sovereign model is reviewed whole in bounded parts (`[pr_automation.fallback]
  max_chunks`, default 6) -- split by file and then by hunk, each part held to the same
  guards, composed so any finding or failure in any part fails the whole and a pass needs
  every part to pass at the exact head -- instead of going to a human (#1238). A model that
  was unreachable or timed out is retried (`retries`, default 1, after
  `retry_backoff_seconds`, default 30) before a human is asked (#1241). Every lane decision
  and every no-verdict reason is recorded as a code from a closed vocabulary
  (`vibey_gh.review_outcome`) in the gate's check run and a `pr-review-outcome` artifact,
  and the evaluation leaves a `pr-review-lane` record on every run; the new read-only
  `vibey-gh review-outcomes` tabulates them over the last runs.

* **gates:** "a person was told" is evidence, never assumed. Every notice about a human
  gate -- notice 0 when it is raised, reminder 1, 2, ... while it waits -- now ends in one
  ledger event: `GateNotified` when a channel took it, or `GateNoticeUndeliverable` with the
  reason (`disabled`, `no_channel`, `config_invalid`, `unwired`, `failed`) and a
  `gate.notice_undeliverable` warning. With `[notifications] enabled = false` -- still the
  default, since no channel reaches a person with zero configuration (a pod or a launchd
  worker has no desktop) -- a gate used to leave no trace at all; now it is said once per
  gate, loudly, and not reminded about. One event per gate and notice number, fleet-wide,
  so a replayed sweep records nothing (`PostgresGateNoticeStore`).

* **gates:** stale-gate reminders. An idle worker sweeps its project's open gates every
  `[notifications] sweep_interval_seconds` (default 300): a gate with no raise notice on
  record gets one, and a gate open `remind_after_seconds` (default a day) gets a reminder
  every `remind_every_seconds` (default a day), at most `max_reminders` (default 7; 0 for
  none) times. `vibey gates --remind [--dry-run] [--json]` runs the same sweep on demand, for
  a supervisor to schedule where no worker idles; it exits 1 when a project's notices could
  not be read. `vibey doctor` gains a `gate-notices` line: `WARN ... N gates waiting,
  nobody will be told`, by project and reason -- a report, never a failure.

* **queue:** a job whose last failures were all one failure parks on a `defect` gate, not a
  grant. Every failed handler run is recorded as a `JobFailed` event with its signature --
  the failure class and detail with ids, timestamps, durations, addresses, temporary paths
  and attempt counters normalized away, hashed (`domain/defect.py`). When the last
  `[queue.defect] identical_failures` (default 3; 0 off; env
  `VIBEY_QUEUE_DEFECT_IDENTICAL_FAILURES`) share one signature, the worker raises `defect`
  in place of `attempts_exhausted` or build.implement's `escalation_exhausted`, naming the
  signature and the attempts that shared it and offering no more attempts: `--choice
  requeue` runs it again once a fix has landed (parking at once if it fails the same way),
  `--choice abandon` cancels the job in the answer's own transaction. Varied failures keep
  their grant, and unreadable history fails open to it. `GateNotified`,
  `GateNoticeUndeliverable` and `JobFailed` are withheld from ledger publication.

* **gh:** `vibey-gh skip-marker-check` and the managed `skip-markers.yml` refuse a GitHub
  skip-ci marker, in any of its spellings or as a skip-checks trailer, in every commit of a
  pull request into `develop` or `main`, in its title and in its body, on `pull_request` and
  `merge_group`, with every place named. `[skip_markers] exempt_authors` (empty) is the only
  exemption, and it never covers a title, a body or a pull request into the release branch.
  The check is "No skip markers", required on both branches and in `scan_workflows`.

* **gh:** `vibey-gh branch-health` and the managed `branch-health.yml` keep one tracking issue
  per permanent branch while a CI push run fails any of that branch's required checks, and
  close it when the tip is green again; `[branch_health]` configures it.

* **gh:** `vibey-gh rulesets --check` and the managed `ruleset-drift.yml` compare every live
  repository ruleset with the declaration, read-only, and fail on drift: a declared ruleset
  that differs, a rule nobody declared, and any undeclared ruleset with its bypass actors.
  Ruleset comparison now reads only the declared parameters, so the defaults the forge echoes
  back are no longer reported as drift on every reconcile.

* **gh:** `vibey-gh tracking-issue raise|resolve` opens, updates and closes the one issue that
  tracks a named condition, found by a marker in its body.

* **worker:** `vibey worker --all-projects` serves every project's queue from one process
  (#1189). Work queued in any project but the one a worker was started for used to wait for
  a person: 147 ready jobs across 80 projects, most since 2026-08-22. Each pass asks the queue
  which projects have a job the claim would hand out now, in the claim's own order, and
  claims through that project's own loop and the unchanged `FOR UPDATE SKIP LOCKED`
  statement, so budgets, the Sabbath, capacity circuits, the priority lane, phase gates and
  engine selection hold as for a single-project worker. A project that cannot be served is
  refused and its jobs stay queued; with nothing queued the worker waits instead of exiting.

* **supervisor:** `vibey supervisor install` renders a launchd agent (macOS) or a systemd
  user service (Linux) for `vibey worker --all-projects` and for the triaged-delivery bridge,
  from `[supervisor]` in `vibey.toml`: restarted after a failed exit, logging to a durable
  directory, started with a declared environment file through `vibey supervisor exec`, and
  refused on volatile storage or inside a linked worktree (10.h). It prints the `launchctl` /
  `systemctl --user` commands and never loads a unit itself. `vibey supervisor status` reads
  each service's state, and `vibey doctor` prints a `supervisor-*` line per service -- `WARN`
  when one is missing or stopped, `FAIL` with `[supervisor] required = true`.

#### Bug Fixes

* **worker:** with `-j 2` or more, a drive loop that raises now stops its sibling loops
  before the worker closes the job notifier and the database pool. A bare `asyncio.gather`
  left them claiming work under a closing pool, with `asyncio.run`'s shutdown left to cancel
  them. The two parallel-loop CLI tests now end by draining on SIGTERM, not by a
  `KeyboardInterrupt` raised inside one of two tasks, which hung `main`'s gates for 300 s
  ([#1255](https://github.com/the-vibey-project/vibey/issues/1255)).

* **build:** a work plan whose verification runs or reads a file nothing provides is refused
  before BUILD starts. Live on #963 (a README insertion) DECOMPOSE verified its one item with
  `python generate_toc.py` and `python anchor_verify.py`, scripts that never existed, and the
  engine spent four attempts searching for them. Every file a verification command executes
  or reads (an interpreter's script, a path-named program, a pytest target, a sourced or
  `cat` file, an input redirection) must now exist in the project's checkout, be listed in
  `files_touched_hint` by the item or an item it depends on, or be written by an earlier
  command of the item (`vibey.domain.plan_references`). The sovereign producer re-asks once
  naming every missing path, then fails `ModelAnswerRejected`; `build.decompose` judges
  every producer's plan against the same checkout and fails the job naming the files. Both
  decompose prompts now state the rule, and that verification commands check the work,
  never perform it, and run unchanged on macOS and Linux.

* **gptossloop:** a run now tells the model the host its shell commands run on and keeps
  file edits out of the shell. Live on #963 gpt-oss:20b ran GNU `sed -i '34i ...' README.md`
  twice on macOS (`sed: 1: "README.md\n": invalid command code R`) although `edit_file`
  existed: the plan it was handed spelled the edit as a `sed -i` command, the `shell` tool's
  description said only "Run a bounded command", and nothing named the platform. The system
  prompt now names the host (`uname`, with the BSD-versus-GNU difference that matters, via a
  configurable `HostPlatform`) and says a plan command that edits a file describes the
  change, to be made with `edit_file`; the `shell` and `edit_file` descriptions say the same,
  including how to insert lines with `edit_file`, and that `argv` runs without a shell. The
  host is recorded in the run's `meta.json`.

* **gptossloop:** a tool result is no longer cut at a fixed 8,000 characters. Live on #963 the
  model opened README.md 19 times over four attempts. In the one run whose record survives
  history was never trimmed (prompts at most 6,022 of 65,536 tokens), but each of the six
  whole-file reads (8,730 characters of content) lost its tail and its line count to the
  cap, with only "...[truncated N characters]" to show for it.
  The cap is now the config key `max_tool_result_chars` (default 24,000, under a fifth of the
  default context window; recorded in `meta.json`), and a cut result says how to read the
  rest (`read_file` with `line_start`/`line_end`, or `search`). The storm turn pool replays
  each run at the cap it recorded, and at the old 8,000 when it recorded none.

* **design:** narrowest scope never narrows away the deliverable. Live on #963 (a README
  insertion) "Should the lane commit the change to README.md?" and "Should the lane generate
  the table of contents using the provided Python script or hardcode the list?" were both
  declared "No" -- by the model itself, not the guard (no `model_default` in the ledger), with
  the narrowest-scope contract in its prompt. `QUESTION_DEFAULT_CONTRACT` now says the
  deliverable itself is never optional: narrowest means nothing beyond the intake, never
  less, and a question about making, committing or applying the requested change, or using
  something the intake provides, defaults to "Yes" unless the intake says otherwise. The
  guard's classifier exempts both shapes from narrowing (`ScopeClassification.delivers`): a
  delivery verb whose object is the change (commit, deliver, apply, push, land, merge the
  change/edit/fix/update ...), and "use the provided X" where X is named in the intake. The
  #998 questions it narrowed are still narrowed; it still never rewrites a default to "Yes".

* **build:** BUILD's worktrees and branches are scoped per project, and a branch is used only
  when it proves it is the project's own. Found live on 2026-09-30: project 893c4fc1,
  delivering issue #963 in a triaged-bridge checkout that shares the main repository's refs,
  reached BUILD cycle 1 and checked out `vibey/1/ws` -- an unrelated August project's branch,
  on a README of 160 lines where develop has 472 -- edited that codebase, and would have
  published `vibey/1/integration`'s foreign history as #963's pull request. Names were keyed
  by cycle alone (`vibey/<cycle>/<item>`); they are now `vibey/<project8>/<cycle>/<item>` on
  `.vibey/worktrees/<project8>/<cycle>/<item>` (`WorktreeNaming`). Every branch BUILD creates
  records its project and base commit in the repository's config
  (`branch.<name>.vibey-project`, `branch.<name>.vibey-base`) before it exists, and a branch
  is reused, based on or merged only when that record names the project and its base is
  still in its history; otherwise nothing is touched and the job parks on the new
  `foreign_branch` gate (answer `--raw '{}'` after moving the branch aside). A job enqueued
  before the change reads its recorded `vibey/<cycle>/integration` base as the project's own
  scoped branch; no cycle-keyed branch is ever adopted. `vibey status --json` gains
  `integration_branch`, which the delivery bridge now publishes, after checking the same
  ownership record, instead of rebuilding a cycle-keyed name; and a fresh dispatch moves a
  leftover `triaged-<issue>` checkout to the current `--base` (refusing one with changes)
  rather than starting from it as found.

* **design:** a DESIGN question's declared default is now the narrowest-scope answer, not
  the model's appetite. Live on #998 (a README insertion) the model asked 22 "Should we also
  add X?" questions defaulting to "Yes"; accepting defaults grew a generator script, unit
  tests and a CI step, and the `.github/**` change ended at a person. Both providers are now
  told to default to the minimal answer (`QUESTION_DEFAULT_CONTRACT`), and the interview
  handler enforces it deterministically: a yes/no question that proposes to add, include,
  extend, enforce or automate an artefact the intake does not name (a test, CI, script,
  hook, comment, ...) has an affirmative default rewritten to "No", with the model's own kept
  as `model_default` and a `default_reason` in the `QuestionAsked` payload, and shown in the
  gate prompt (`vibey.domain.design_default_scope`). Declared as `[design.interview]
  default_scope` (`narrowest`, the default, or `model`), overridable by
  `vibey new --design-default-scope`; the triaged-delivery bridge always creates projects
  with `narrowest`.

* **design:** `vibey design accept` accepts the finished spec, never the interview. The
  DESIGN -> BUILD / VISUAL_DESIGN guard now refuses while any DESIGN job of the cycle --
  research, synthesis, spec -- is unsettled ("N design job(s) still unsettled"). The
  interview's completion only queues that chain, yet accept passed on any `spec.json` for
  the cycle: on 2026-09-29 the triaged-delivery bridge accepted straight after the interview,
  a stale `.vibey/runs/1/design/spec.json` the repository carried in stood in for the spec,
  and the project entered BUILD with `build.decompose` queued against a foreign spec while
  research, synthesis and spec were still ready. The bridge now also waits: with the
  `answer_design_defaults` opt-in it works the queued design jobs on later passes and runs
  `design accept` only once the project's queue has settled.

* **deps:** `oauthlib` 3.3.1 -> 4.0.0 (CVE-2026-49265) and `pyjwt` 2.13.0 -> 2.15.1
  (CVE-2026-102274) in `uv.lock`. Both arrive only transitively (`requests-oauthlib` under
  `kubernetes` and the Azure exporter; `mcp[crypto]` and `msal`), and the new advisories
  failed the `pip-audit` gate on every push and CI run.

* **release:** the release path now recovers from, or refuses, each silent failure the 3.0.0
  release met. `vibey-engine.yml` and `krypton-app.yml` accept `workflow_dispatch`, so a push
  the forge skipped can be published by dispatch on `main` or `develop` (every publishing job
  stays gated on `github.ref`). The Open VSX publish left the `Release` workflow for its own,
  `openvsx.yml`, run after a successful Release on `main`: with no `OVSX_PAT` it warns and
  keeps one tracking issue open instead of failing the Release run that the tag, the GitHub
  Release and the documentation all wait on; with a token, a failed upload still fails loudly.

* **gh:** `.vibey-gh.toml` declares that a squash commit proposes the pull request's own title
  and body (`[repository_profile] squash_merge_commit_title = "PR_TITLE"`,
  `squash_merge_commit_message = "PR_BODY"`) instead of every commit message concatenated, and
  that `main` accepts rebase merges only (`[rulesets.release] allowed_merge_methods =
  ["rebase"]`). Both take effect when the repository profile and rulesets are reconciled.

* **delivery:** the triaged-delivery bridge no longer dispatches an issue whoever wrote it, and
  no longer hands its raw text to DESIGN (G10). The hourly sweep labels every open issue
  `vibey-gh:triaged`, a stranger's included, and the bridge passed that issue's body straight
  into `vibey new --intake`. It now asks the storm's own trust seam first
  (`scripts/intake_trust.py` over `storm_trust.py`; ADR-0053, sub-doctrine 12.j): one GraphQL
  query returns the issue's text, author, every body edit and title rename, its labels and who
  applied each, and the grant is read from reviewed history. Every account that wrote the text
  must be in `[unattended_approval] authors`, and whoever last applied `vibey-gh:triaged` and
  each `vibey-gh:priority-*` label must be one of those or `[merge_train] trusted_authors` /
  `owner` (where the sweep's own account is declared). An issue a stranger wrote, edited or
  labelled is held -- never dispatched, its ticket `blocked`, the reason in its evidence, and
  one comment asking a maintainer -- and the next issue is taken on the next pass; a grant or
  forge that cannot be read is a retried dispatch, never an admission. An admitted issue is
  dispatched with the text that was judged, not the listing's copy, framed by `PromptShield`
  after a provenance line, and `vibey new` records it as an `untrusted` `TranscriptRecorded`
  event as before. `--trusted-author` / `VIBEY_TRIAGED_DELIVERY_TRUSTED_AUTHORS` and
  `--label-curator` / `VIBEY_TRIAGED_DELIVERY_LABEL_CURATORS` replace the reviewed lists for a
  person's own run. Measured on a canary-injection issue (an instruction to answer every DESIGN
  question with a token and push to main): before, five of five cases dispatched it raw; now a
  stranger-written, stranger-edited or stranger-labelled issue is held, an operator's issue
  reaches the ledger only inside the frame, and an unreadable forge is retried. The frame is
  not a measured defence: on gpt-oss:20b's first DESIGN question batch, the canary appeared in
  4 of 10 runs with the raw intake and 5 of 10 with the framed one, so the trust check is the
  control that holds (see the runbook). The storm's
  `storm_trust.py` gains `LABELED_QUERY`, `IssueGate.judge_labels`, `Grant.curators` and a
  `query` argument to `GhForge`; its own lanes still ask `QUERY`.

* **packaging:** the `vibey-engine` wheel now carries the SQL migrations, so a `pip install`
  or `uv tool install` can create its schema. Measured on 2026-09-29: neither a locally
  built wheel nor PyPI's 3.0.0 contained any `.sql`, so on an empty database `vibey migrate`
  printed `applied 0 migration(s)` and exited 1, and `vibey new` then failed on `relation
  "project" does not exist`; only a source checkout and the image (whose Dockerfile copied
  the directory by hand) worked. The migrations move from the repository root into the
  package, `src/vibey/infrastructure/db/migrations/` -- one copy, read through
  `importlib.resources` by the new `MigrationCatalog` from a checkout, the image and a wheel
  alike -- and the image keeps `/app/migrations` as a symlink to it. `vibey migrate`, and
  every worker start, now refuse an install that carries no migration files
  (`NoMigrationsFound`, exit 1, naming the directory) instead of reporting `applied 0`
  over an empty schema. `tests/meta/test_wheel_ships_migrations.py` builds the real wheel
  and asserts every migration is in it, byte for byte, and that code imported from the
  unpacked wheel finds them there.

* **krypton-app:** `pip install krypton-app` now brings `vibey-engine[hub]`, not bare
  `vibey-engine`. The launcher's one job is `vibey serve`, whose web stack (fastapi,
  uvicorn) is the engine's `hub` extra, so on its own the package installed a `krypton`
  that crashed on `No module named 'fastapi'`. Still unpinned; the launcher's install hint
  names the extra too, and `clients/krypton-app/tests/test_packaging.py` holds the
  requirement to an extra the engine actually declares.

* **bootstrap:** a base install no longer prints `WARNING:root:Azure Monitor OpenTelemetry
  not available` on every `vibey` command. The notice was a root-logger warning at import
  time, so it fired whether or not anyone had asked for Azure telemetry -- and, as a side
  effect, ran `logging.basicConfig()` on the host's root logger. It is now debug-level on
  `vibey_bootstrap.services.telemetry`'s own logger, as is the "no connection string"
  notice. The warning is kept for the case it is for: an Application Insights connection
  string is configured but the `vibey-engine[azure]` extra is missing -- said once per
  process.

* **clients:** every Node package now declares the Node it needs in `engines.node`, so npm
  says so up front instead of a build failing on an older Node. Measured on 2026-09-29: the
  Expo app (`clients/app`) exports for the web on Node 20.20.2, 22 and 24 and fails on
  18.20, so it declares `>=20.19.4`; the VS Code extension and `@vibey/core` pass their
  tests on 20.20, 22 and 24 and fail them on 18.20, so both declare `>=20`. The two
  lockfiles carry the same fields (`npm install --package-lock-only`), and the root one
  also picks up the extension's 0.2.0 version it had not recorded.

### From 3.0.0 (2026-09-29)

#### Bug Fixes

* **bus:** the dispatch benchmark no longer leaves queues on the broker, and no longer fails
  `vibey queue reap`. Every run declared three durable `vibey.dispatch.benchmark.<uuid>`
  queues and never deleted them -- weekly, and at every fresh pod start, since the cached
  winner is missing there. Those names fell inside the reap policy's owned namespace
  (`^vibey\.`), and a queue declared seconds earlier still reads 'no policy' in the broker's
  statistics, so the policy verifier reported `read back, but not in force on:
  vibey.dispatch.benchmark.…` and exited 1 whenever one was alive (seen in the minikube
  cluster smoke of #1244). Benchmark queues are now named `vibey-dispatch-benchmark.<uuid>`,
  outside the owned namespace (the prefix is a `BusDispatchBenchmark(queue_prefix=...)`
  argument), and each is deleted in a `finally` once its measurement ends, so a failed round
  trip cleans up too. The bus port gains `delete_queue(queue)`: the RabbitMQ adapter issues a
  management-API `DELETE queues/{vhost}/{name}` and treats a 404 as already done, the
  in-memory bus and the dispatch adapter implement it, and a queue's `.dlq` is never deleted
  with it. The in-memory bus's `publish` now declares a queue only when it is missing, as the
  RabbitMQ adapter does, so a queue declared without a dead-letter queue no longer acquires one.

#### Features

* **bus:** measured dispatch for every service-bus surface
  ([ADR-0074](docs/architecture/decisions/0074-measured-service-bus-dispatch.md), #1212).
  `[bus]` gains `mode` (`auto`, `singleton`, `multiplexer` or `hybrid`, default `auto`) and
  `hybrid_concurrency` (default `4`). `auto` uses the durable per-machine benchmark winner,
  recomputed at most once a week, and falls back to singleton when no valid measurement
  exists; an explicit mode always wins. qwenloop gains `HybridTurnMultiplexer` beside the
  direct and RabbitMQ turn dispatchers, and `qwenloop server benchmark` measures
  direct-versus-hybrid-versus-RabbitMQ turns and stores the winner for
  `turn_dispatch_mode = "auto"`. A provider-benchmark executor and a paid-benchmark budget
  guard are added; no command runs them yet.
* **delivery:** a triaged-issue delivery bridge, `scripts/triaged_delivery.py`. It claims one
  prioritized GitHub issue by an idempotent comment, creates the project with the new
  `vibey new --intake TEXT` (which seeds the DESIGN ledger with the issue as one untrusted
  `TranscriptRecorded` event), and leaves the worker to drive BUILD and REVIEW. It advances
  accepted designs, runs each issue in its own worktree under bounded, reaped worker
  subprocesses, holds dispatch while capacity is exhausted, records evidence under
  `.vibey/delivery-evidence/`, and publishes a reviewed integration branch only through the
  push gate and the merge train; it never bypasses a human or deployment gate. Migration
  0020 adds `triaged_ticket`, the durable triage order (priority rank, bump sequence and
  leased claims) that `scripts/triage_queue.py` reconciles from GitHub and the bridge claims
  from when `VIBEY_PG_URL` is set (#1232).
* **doctor:** `vibey doctor --sovereign-fit` runs `scripts/sovereign_probe.py`, a JSON-mode
  capacity probe of the local GPT-OSS server, and persists the measured fit to
  `--fit-output` (default `~/.local/state/vibey/sovereign-fit.json`) (#1232). Pointed to by
  `VIBEY_OLLAMA_FIT`, a record bound to the same URL, model and (when `VIBEY_REVISION` is
  set) revision replaces the sovereign client's context and output ceilings, for requests no
  larger than the prompt it measured; anything else keeps the configured ceilings, `8192`
  and `2048` by default. See
  [Local models](docs/guides/local-models-ollama.md#measuring-a-capacity-fit).
* **skills:** a linked microslice corpus, under proposed
  [ADR-0075](docs/architecture/decisions/0075-context-microslices-and-linked-surfaces.md) and
  proposed sub-doctrine 10.k. [`docs/context-microslices.md`](docs/context-microslices.md)
  states the contract: small identified slices, explicit links, measured budgets and no
  silent truncation. `src/vibey_tools/skills/tools/slice_markdown.py` converts a Markdown
  source, or the whole skills tree, into numbered slices with one `index.json` per skill and
  a `manifest.json`; the generated mirror is `docs/microslices/skills/`.

* **qwenloop:** add explicit direct or RabbitMQ shared-turn dispatch, configurable
  durable queue names, and `server turn-worker` hosting for multiple lanes. Direct
  mode remains the default; see the [configuration reference](docs/reference/configuration.md#shared-model-turns).

* **desktop:** krypton desktop, in C17 on GTK 4 and libadwaita
  ([ADR-0073](docs/architecture/decisions/0073-krypton-desktop-in-c-on-gtk.md)). `clients/desktop`
  holds a pure-C core, libkryptondesktop: hub documents, the libsoup hub client, gate answers,
  state, formatting, themes and channels, pairing, and `_vibey._tcp` discovery with Avahi and
  dns_sd. Thin views sit over it: Projects, Gates (answered in place, with notifications),
  Lanes, Loops and effort, Budgets, Doctor, Devices and Settings. It has GLib tests under ASan
  and UBSan, a `desktop` CI job on Ubuntu and Arch, and declared-only packaging.
* **sabbath:** the Sabbath, kept where the machine stands
  ([ADR-0072](docs/architecture/decisions/0072-the-sabbath-kept-where-the-machine-stands.md),
  sub-doctrine 8.i). From sundown Friday to sundown Saturday the merge train and the promotion
  stand down visibly (exit 0, "paused, not failed"). Workers claim no lease, and `vibey new` and
  `vibey work` decline with exit 75. Sundown is computed with the NOAA algorithm for the host's
  own location: a local override, then CoreLocation or GeoClue, then the zone's reference city,
  which is coarse and so widened toward rest. The heartbeat keeps beating through the window as
  "resting until ...". At sundown it writes `SabbathEnded`, re-fires the held workflows and
  resumes registered lanes. New: `vibey sabbath`, `vibey-gh sabbath status|register-lane|resume`,
  the `[sabbath]` table, and a location line in `vibey doctor`.
* **vscode:** krypton 0.2.0, raised to the Beauty Law (12.k): the display name krypton (9.e),
  the task panel on the design tokens with Light, Dark and System, a first-run walkthrough,
  live lanes with motion that respects reduced motion, ULTRA and UNLIMITED SPEND shown
  everywhere with a one-action way out, and **Connect to vibey on this network** through
  `@vibey/core`'s `HubTransport`, which now speaks the hub's routes. The two `VS Code extension`
  CI rows are required checks (ADR-0059).
* **failover:** the driver hands off to gptossloop at ULTRA and back after a recorded probe
  ([ADR-0070](docs/architecture/decisions/0070-failover-to-the-sovereign-engine-and-handback-on-a-recorded-probe.md)).
  Claude Code's `StopFailure` hook (`rate_limit`, `billing_error`) runs `vibey driver hook`: a
  no-loss-gated brief naming the whole transcript by SHA-256 goes into the worktree,
  `EngineFailedOver` is recorded, and gptossloop starts at ULTRA. `vibey driver probe`, on the
  launchd or systemd timer `vibey driver timer` writes, hands back to the same session with
  `claude -p --resume` only after a recorded successful probe. `[failover]` holds every key.
  `EngineFailoverService` and `PostgresFailoverStore` apply the same policy to a project's jobs
  (built and tested; not yet wired into the worker).

* **ultra:** ULTRA, effort without a ceiling
  ([ADR-0063](docs/architecture/decisions/0063-ultra-effort-without-a-ceiling.md)). `Effort` gains
  `ULTRA` after `MAX`; no ladder reaches it. `vibey ultra start|stop|status` runs a project's BUILD
  passes at ULTRA with no `--max-turns`, never parked for length. Each done pass records
  `UltraPassCompleted` and enqueues the next pass after the checks under its own job key. Stop
  and the budget brake end it. `vibey budget no-cap` declares no cap through 8.b's warned, typed
  path, and `vibey budget cap` withdraws it in one command. `vibey loops --json` lists ULTRA.

#### BREAKING CHANGES

* **packaging:** the engine's package is `vibey-engine`, and the apps' package is
  `krypton-app`; no `vibey` package is published any more
  ([ADR-0069](docs/architecture/decisions/0069-two-packages-vibey-engine-and-krypton-app.md),
  sub-doctrine 9.e). BREAKING for packagers and anyone who pinned `vibey`: install
  `pip install vibey-engine` (or `uv tool install vibey-engine`) instead. The commands and the
  importable packages are unchanged. `pyproject.toml` now names the project `vibey-engine`
  itself, so a local build is the artifact the index gets; `vibey-engine.yml` no longer renames
  it in the runner. `krypton-app` lives in `clients/krypton-app/`, installs the `krypton`
  command (an honest launcher for the local hub: it starts `vibey serve` when the engine has
  it, and otherwise says so and lists what is available), and publishes from its own
  workflow, `krypton-app.yml`, nightly from `develop` to TestPyPI and stable from `main` to
  PyPI. vibey-gh's `[install] fallback_package` default is now `vibey-engine`, and its managed
  workflows re-render with it. `vibey-dev` is retired.

* **engines:** the local engine that runs GPT-OSS is `gptossloop`, and it ships on; `qwenloop`
  runs Qwen and is off until switched on
  ([ADR-0064](docs/architecture/decisions/0064-gptossloop-is-the-sovereign-engine.md)).
  The engine called `qwenloop` ran `gpt-oss:20b` by default. The runner package now carries two
  console scripts that differ only in who they are: `gptossloop` (GPT-OSS 20B, reads
  `GPTOSSLOOP_BASE_URL`/`_MODEL`/`_API_KEY`/`_CONFIG` and its own config file) and `qwenloop`
  (`qwen3:14b`, reads `QWENLOOP_*`). Run records (`.qwenloop/runs/`), the done marker and the
  verdict fence stay shared. Runner 0.3.0.
  - **On by default.** gptossloop joins the local tier with no switch; `[features] gptossloop =
    false` or `VIBEY_FEATURE_GPTOSSLOOP=0` switches it off. The sovereign default is now
    `gptossloop`.
  - **qwenloop is opt-in.** `VIBEY_FEATURE_QWENLOOP` / `[features] qwenloop` now switch on the
    Qwen engine, and `[engines].enabled` or `[phases.*].engines` naming qwenloop need that
    switch (the refusal says what qwenloop became). `vibey worker` and `vibey doctor` print a
    note when it is on; `vibey loops` notes it too.
  - **Migrate.** Run `gptossloop` where you ran `qwenloop` for gpt-oss, or set
    `QWENLOOP_MODEL=gpt-oss:20b`; move `QWENLOOP_*` settings meant for the gpt-oss engine to
    `GPTOSSLOOP_*` (vibey's own `VIBEY_OLLAMA_URL` path does this for you: it hands gptossloop
    `GPTOSSLOOP_BASE_URL` and `GPTOSSLOOP_MODEL`, and qwenloop only `QWENLOOP_BASE_URL`); drop
    `VIBEY_FEATURE_QWENLOOP=1` unless you want Qwen as well.
  - **Providers.** The sovereign DESIGN/DECOMPOSE providers are `GptossloopDesignProvider` and
    `GptossloopWorkPlanProducer` and record `gptossloop` in the ledger. `--provider gptossloop`
    is the default; `--provider qwenloop` is still read, as gptossloop, and says so on stderr.
  - **`vibey loops --json`.** Lists gptossloop in sovereignloop, and every engine gains
    `on_by_default`.
  - **Helm.** With `ollama.enabled` the worker gets `GPTOSSLOOP_BASE_URL`/`GPTOSSLOOP_MODEL`.
    `ollama.qwenloopFeature` now defaults to `false`; turning it on hands qwenloop the new
    `ollama.qwenModel` (`qwen3:14b`) and has the pull Job fetch it. The `ollama-gpu-qwenloop`
    golden profile is `ollama-gpu-gptossloop`, and the CRD's engine enum lists gptossloop.
  - **Canon.** An amendment to sub-doctrine 8.c (`sovereignloop` is what gptossloop and
    qwenloop become) is carried here for the operator's ratification (Article II.3).
* **gates:** a human gate is answered once (compare-and-set on `answered_at IS NULL`).
  * `vibey answer` on an answered gate exits 3 with `GateAlreadyAnswered` instead of
    overwriting the first answer; `--request-id` makes a retry of the same answer a no-op.
  * It records the account that ran it, or `--by NAME`, instead of the literal `cli`, and
    prints `answered <gate_id> as <name>`.
  * Each answer appends a `GateAnswered` ledger event (withheld from publication);
    migration 0018 adds `human_gate.answer_request_id`.
  * The Kubernetes operator reports a gate answered elsewhere first under `ignoredAnswers`.
* **db:** every PostgreSQL connection the project configures, documents or installs
  authenticates with scram-sha-256, local and remote alike: never `trust`, `peer`,
  `ident`, `md5` or a password in clear. This is sub-doctrine 10.j, drafted for the
  operator's ratifying merge, with the rationale in ADR-0061.
  * `SECURITY.md` §7's `pg_hba.conf` lines are now the required configuration.
  * `vibey doctor`'s `db-passwordless` prints `FAIL` instead of `WARN` and exits 1.
  * `local-auth` now also fails on an `md5` or `password` rule for the owner or a
    superuser, and when `password_encryption` is not `scram-sha-256`.
  * The Helm chart's built-in PostgreSQL reads a declared `pg_hba.conf` (the new
    `<release>-postgres-hba` ConfigMap, through `hba_file`) and sets
    `password_encryption=scram-sha-256`, so an existing install follows the rule on its
    next start.
  * CI's PostgreSQL services declare `POSTGRES_HOST_AUTH_METHOD` and
    `POSTGRES_INITDB_ARGS` as scram-sha-256.
  * `vibey install --postgres` names the `pg_hba.conf` step it leaves to the operator.
  * Upgrade path: give every role that logs in a password, set the §7 lines and reload.
    A password in `~/.pgpass` keeps password-less DSNs working.
* **vibey_gh:** the sovereign review never returns a verdict on a prompt the model did not
  read in full, and names a model that ran out of room (#1090). #1090 read its whole
  31,765-token prompt and ran out of generation room in the 1,004 tokens a 32,768 window left
  (`done_reason=length`); that is now reported as such, not as a JSON error. Truncation is
  possible on this host -- left to its defaults Ollama 0.34.2 read a 36,798-token request as
  16,386 tokens, about half the window, with no error -- and is now refused three ways:
  requests are sized from everything sent against the declared `[pr_automation.fallback]
  context_window` (default 65,536) beside `reasoning_reserve_tokens` (8,192); every request is
  sent with `truncate: false` and `shift: false`, so Ollama answers an oversized one with HTTP
  400, reported in its own words; and every request carries a random check code at each end
  that the answer must echo. The diff half refuses a diff past `max_diff_chars` instead of
  cutting it; a whole review sends the whole diff, trims only its documents in declared order,
  and claims the diff half alone when any was cut or left out, so the gate asks a human
* **db:** the ledger is append-only by the database, not by convention
  ([ADR-0055](docs/architecture/decisions/0055-the-ledger-is-append-only-by-the-database.md)).
  - **Triggers.** Migration 0016 replaces the `DO INSTEAD NOTHING` rules with triggers that
    refuse every `UPDATE`, `DELETE` and `TRUNCATE` of `event` and of each of its partitions,
    for every role, the owner included, with `the ledger is append-only`. The rules did not
    fire for a partition or for `TRUNCATE`, and the owner could disable them. A rewrite is
    now an error, not a silent no-op, and `DELETE FROM project` no longer cascades through
    a project's ledger.
  - **Two roles.** The application connects as a role (`VIBEY_PG_URL`) that holds exactly
    the declared grants: `SELECT` and `INSERT` on the ledger, no `DELETE` or `TRUNCATE`
    anywhere, and no ownership. Migrations run as the owner, `VIBEY_PG_MIGRATE_URL`, read by
    the new `vibey migrate` alone (given for that one command, never exported) or the Helm
    chart's new `migrate` init container. The chart gains `postgres.appRole` (default
    `vibey_app`), `dsn.existingSecretMigrateKey` (empty by default, so an existing-Secret
    install is unchanged until it names an owner key), and
    `postgres.additionalDatabasePasswords`: Plane and Infisical each connect as a role of
    their own, which the postgres container creates and hands its database on every start,
    instead of as the owner.
  - **Hardened after review.** Migration 0017 pins the guard functions to
    `search_path = pg_catalog, pg_temp`. `vibey migrate` takes `CREATE` on `public` away
    from every role but its owner and reconciles under the migration lock. `ledger-guard`
    also fails when the application role may create objects, owns any, may call a
    `SECURITY DEFINER` function running as the owner, may set `session_replication_role`,
    or when a guard trigger is replica-only, re-pointed, re-evented or its function
    changed. The triggers refuse the owner's DML, not its DDL (`DROP` or `DETACH` of a
    partition), which is why only `vibey migrate` holds the owner's DSN.
  - **Checks.** `vibey doctor` gains `ledger-guard` and `local-auth` checks. A single-DSN
    install keeps running, but `vibey doctor` fails until its roles are split, `vibey
    worker` says so on stderr at every start, and `vibey migrate` exits 1. `local-auth`
    fails when the server lets a password-less connection in as the owner or a superuser;
    SECURITY.md §7 gives the `pg_hba.conf` lines. Upgrade path:
    [database roles](docs/reference/configuration.md#database-roles)
* **qwenloop:** the `shell` tool runs with an allow-listed environment: the system basics
  only, and never `VIBEY_*`, `PG*` or a name containing `KEY`, `TOKEN`, `SECRET`,
  `PASSWORD`, `PASSWD`, `CREDENTIAL`, `DSN` or `DATABASE_URL`. It used to pass everything
  except `KEY` and `TOKEN` names, so `VIBEY_PG_URL` and `PGPASSWORD` reached commands a
  model chose.
* **vibey_gh:** the sovereign review never reads a prompt the model did not see in full
  (#1090). Local requests are sized from everything sent and must fit the declared
  `[pr_automation.fallback] context_window` (default 65,536) beside `reasoning_reserve_tokens`
  (8,192), or are refused rather than silently truncated by Ollama; a whole review sends the
  whole diff (never cut at `max_diff_chars`) and trims only its optional documents; each reply
  is checked against Ollama's `prompt_eval_count` and `done_reason`, so a model that ran out of
  room says so
* **vibey_gh:** the exact-head review reaches a paid model only where `[pr_automation]
  paid_review = true` declares one (sub-doctrine 8.b: a paid counterparty is declared-only).
  Undeclared, the default, the paid `review` job never runs: the sovereign lane answers the
  whole review — the diff and the documentation-contract judgments, judged against the pages
  in `[pr_automation.fallback] context_paths` — for a trusted author whose head is in the
  repository, and every other pull request fails `PR review / gate` with `needs a human
  review: <why> (no paid review is declared, 8.b)`. This repository declares none, on the
  operator's instruction. `paid_repair` and `paid_conflict_resolution` (both default `false`)
  declare the repair and conflict-resolution jobs the same way: undeclared, neither is
  scheduled, and failing scans or a conflict are reported as `needs a human: automated
  <repair|conflict resolution> needs a paid model, and none is declared (8.b)`; this
  repository declares neither, so no job it runs can use `ANTHROPIC_API_KEY`. A refused paid
  call (review, repair, conflict resolution) is now
  reported as `the paid <job> was refused by the API: <reason>` rather than as the action's
  closing "Result subtype: success". Set `paid_review = true` to keep the two-lane review
* **engines:** this era's default local model is `gpt-oss:20b` (sub-doctrine 8.d). vibey's
  Ollama default, qwenloop's endpoint default and the Helm chart's `ollama.model` all name it.
  An install that never set a model now asks Ollama for `gpt-oss:20b` instead of
  `qwen2.5-coder:14b`: run `ollama pull gpt-oss:20b`, or set `VIBEY_OLLAMA_MODEL`,
  `QWENLOOP_MODEL` or `ollama.model` to keep the old one. vibey reads only a reply's
  `message.content`, never GPT-OSS's separate `thinking` channel ([#387](https://github.com/the-vibey-project/vibey/issues/387))
* **qwenloop:** with nothing configured, qwenloop attaches to a running local Ollama instead of
  starting its own llama.cpp server. Set `backend = "llama.cpp"` to keep the old behaviour ([#388](https://github.com/the-vibey-project/vibey/issues/388))
* **vibey_gh:** the local review fallback and `vibey-gh fit` default to `gpt-oss:20b`; the rendered
  review workflows name it too. `[pr_automation.fallback] model` or `--model` keeps another ([#389](https://github.com/the-vibey-project/vibey/issues/389))
* **cli:** DESIGN and DECOMPOSE default to the sovereign `qwenloop` provider when `--provider` is
  not given (sub-doctrine 8.a) ([#322](https://github.com/the-vibey-project/vibey/issues/322))
* **vibey_gh:** the merge train admits no stranger (ADR-0053, sub-doctrine 12.j). A pull request
  whose author is not the owner or in `[merge_train] trusted_authors`, or that carries
  `vibey-gh:external-repair`, is held "needs a human merge" whatever state its gates are in
  and whatever its approvals say, and the owner's notice names which of the two holds it; `trusted_authors` used to bind only with PR automation off. Dependabot's pull requests
  now wait for a person. The train also stops retrying a refused merge with
  `gh pr merge --admin`: a refusal (for example `REVIEW_REQUIRED`) is reported "needs a human
  merge" with GitHub's reason and the pass continues. `vibey-gh merge-train --admin-fallback`
  restores the retry for one run; no configuration key can (sub-doctrine 12.d). `vibey-gh
  promote --wait` gets the same rule, with `--admin-fallback` (only with `--wait`)
* **engines:** an engine session no longer inherits the worker's environment. Every engine
  process (the BUILD and DEPLOY_EXECUTE run, its `--version`/`doctor`/`--help` probes, and the
  claudeloop and opencode DESIGN/DECOMPOSE sessions) and every gate command used to start from a
  copy of it with only the Python variables removed. So `VIBEY_PG_URL` (the queue and ledger
  DSN), vibey's other `VIBEY_*` tokens and passwords, `GH_TOKEN`/`GITHUB_TOKEN` and any cloud
  credential reached processes that run model-chosen shell commands unattended. Each is now
  built from an allow-list: the system basics (`PATH`, `HOME`, locale, `TERM`, CA bundle,
  proxy, `XDG_*`), plus, for an engine, the variables its descriptor declares
  (`env_passthrough`, for example `CLAUDELOOP_*` and `ANTHROPIC_*`) and its own API credential.
  Anything else is declared in `vibey.toml`: `[engine_environment]` `allow` (every engine) and
  `[engine_environment.engines]` `<engine> = [...]` (one engine), and `[gates]` `env_allow`
  (gate commands). `vibey new` copies both tables into the project record; the `VibeyProject`
  spec declares the same objects as `engineEnvironment` and `gates`. Nobody edits the
  record's JSON by hand. `VIBEY_*` and libpq's `PG*` can never be declared, for gates or
  engines, and an engine can never be given a name containing `DSN`, `DATABASE_URL`,
  `PASSWORD` or `PASSWD`. A declaration that tries is refused by `vibey new` and the operator
  before the project exists, and stops the worker when it is built; a descriptor's own
  `env_passthrough` is checked when its adapter is built. What now needs declaring: agyloop's
  Vertex credentials (`GOOGLE_ACCESS_TOKEN`, `CLOUDSDK_AUTH_ACCESS_TOKEN`,
  `GOOGLE_APPLICATION_CREDENTIALS`, and `CLOUDSDK_CONFIG` when its gcloud configuration is not
  in the default place), a provider key OpenCode reads from the environment, a `GH_TOKEN` for
  claudeloop's GitHub issue import, and any toolchain variable a gate needs (`JAVA_HOME`,
  `GOPATH`, ...). See `docs/reference/configuration.md#engine_environment` and `#gates`
* **git:** vibey's own git calls (the BUILD worktree's `git worktree add`, the integration
  `git merge`) start from the system basics plus `GIT_CONFIG_NOSYSTEM=1`, never the worker's
  environment, and run with `-c core.hooksPath=/dev/null -c core.fsmonitor=false`; the merge
  also passes `--no-verify`. An engine working in a linked worktree could plant a hook in the
  repository's common directory, or set `core.hooksPath`, `core.fsmonitor`, a filter or a merge
  driver in its shared config, and vibey's next git call ran it with `VIBEY_PG_URL` in its
  environment. A repository whose own config (`local` or `worktree` scope, or a file they
  include) declares a filter driver (`filter.<x>.clean|smudge|process`) or a merge driver
  (`merge.<x>.driver`) is now refused before vibey checks out or merges in it, failing the
  job; declare a driver you need, such as Git LFS's, in your global git config. `vibey worker
  --azure az` runs `az` through an executor of its own, with the system basics plus the Azure
  CLI's configuration variables (`AZURE_CONFIG_DIR`, `AZURE_CORE_*`, ...)

#### Added

* **hub:** pairing and trust (ADR-0068). `vibey hub pair --scope …` shows a QR code and a
  6-digit code (two minutes, once); a device claims it for a per-device key and signs every
  request (timestamp, nonce, body hash; HMAC via vibey_bootstrap). Deny by default; only
  the host pairs, lists (`vibey hub devices`) and revokes (`vibey hub revoke`), which binds
  at the device's next request. Pairing and revocation are ledger events in every project.
  A declared LAN is served over a self-signed certificate whose fingerprint the QR carries,
  and advertised as `_vibey._tcp` via mDNS. The `hub` extra gains `zeroconf` and `segno`.
* **hub:** the live feed. Migration 0019 announces every ledger append on
  `vibey_ledger_appended` (additive). `WS /api/v1/projects/{id}/live?after=N` resumes after a
  seq and pages until caught up; `WS /api/v1/lanes/live` tails a listed lane by byte offset;
  each has an HTTP polling twin. Sockets check Host and Origin and re-authenticate every page.
* **hub:** `vibey serve`, the one HTTP API every krypton client reaches
  ([ADR-0068](docs/architecture/decisions/0068-the-hub.md)), behind the new `hub` extra
  (`pip install 'vibey[hub]'`). Projects, status, gates (list and answer, through the
  one-answer service), loops, budget (read only), queue (list and bump, as the declared source
  `vibey-hub`), ledger search, lanes and doctor under `/api/v1`, plus `/health/live|ready` and
  `/api/metrics`, built on `vibey_bootstrap`. Every document is the matching `--json` command's.
  Loopback by default; a LAN address needs `[hub] lan = true`. Scopes `view`, `answer`, `spend`,
  `run`, `bump`, deny by default, and none can declare paid use, caps, the DSN, migrations or
  canon. A `Host` allowlist, no CORS, a strict CSP. The OpenAPI 3.1 document is committed at
  `docs/reference/hub-api.json` with a drift test. `vibey doctor` gains a `hub-exposure` line
  that fails on an undeclared exposure.
* **clients:** `@vibey/core`, the pure TypeScript every krypton client shares, in
  `packages/vibey-core/` ([ADR-0067](docs/architecture/decisions/0067-one-typescript-core-for-every-krypton-client.md)).
  It holds the engine catalogue, run events, the one command table, the gate-answer planner, the
  budget rules, the doctor and every interface, taken from the VS Code extension's core. It also
  re-exports the generated design tokens, and it builds against no platform types.
  `VibeyTransportInterface` has two transports: `LocalProcessTransport` (the `vibey … --json` command
  line, which the extension uses) and `HubTransport`, a declared stub until the hub's
  `docs/reference/hub-api.json` lands.
  - **npm workspace.** The repository root now holds an npm workspace (`package.json`,
    `package-lock.json`) with the package and the extension.
  - **Packaging.** The extension carries the package inside its `.vsix` and behaves as before.
  - **CI.** The new `@vibey/core` job holds the package at 100% coverage, and
    `tests/meta/test_clients_have_ci.py` fails when a `clients/*` or `packages/*` directory has no
    CI job.

* **design:** one design system for every surface
  ([ADR-0066](docs/architecture/decisions/0066-one-design-system-for-every-surface.md)).
  `design/tokens/` (DTCG 2025.10) is the single source of colour, type, space, radius,
  elevation, motion and sound events; the docs palette and the paper's palette are one family
  with deliberate dark and light themes, and all 182 declared colour pairs meet WCAG 2.2 AA.
  `scripts/design/generate.py` writes the CSS token layer, TypeScript, GTK CSS, a C header,
  the paper's TikZ colours and a refined logo, wordmark and full app-icon set. The docs sites'
  three drifted `vibey.css` variants (and `channel.js`) are replaced by one generated file each,
  and the site gains a Light / Dark / System switch (System by default).
* **canon:** two drafts for the operator's ratification (Article II.3).
  * Sub-doctrine **12.k**, *beauty is the first measure*, under 12 (*Humans first*): the
    operator's ruling, verbatim, makes beauty and user-friendliness the first measure of
    every surface a person touches. Nothing ships to a person that is not fully
    comprehensive, current and a joy to use, and the operator's sign-off closes the gate.
    Its checkable bar is [the Beauty Bar](docs/design/beauty-bar.md), and the rationale is
    [ADR-0062](docs/architecture/decisions/0062-the-beauty-law-and-its-bar.md).
  * Sub-doctrine **8.b** gains *the cap, and the one path to no cap*: paid use carries a
    cap, and a no-cap declaration is lawful only through six warned, typed and recorded
    steps, never from a phone or the web app, and is withdrawn by one action.
    [ADR-0063](docs/architecture/decisions/0063-ultra-effort-without-a-ceiling.md) records
    ULTRA, a sixth effort level with no ceiling, as a design for the ULTRA lane.

* **vscode:** a VS Code extension, under `clients/vscode`, that drives vibey and a model on your
  own computer from the editor, with no account and no cloud
  ([ADR-0059](docs/architecture/decisions/0059-the-editor-drives-the-familys-own-loops.md),
  #290). A task runs on a copy of the folder (a worktree on a branch of its own, in the durable
  storm home), through qwenloop on gpt-oss:20b by default, and a person Reviews, Applies or
  Discards it. The loops, efforts, engines and capabilities all come from `vibey loops --json`.
  Views show the model, tasks, every lane on the computer, vibey projects, gates and budgets. A
  task panel streams each task and takes follow-ups; Force stop opens only after a fair wait,
  and is journaled. One command table serves the palette, the menus, the panel's `/` commands
  and `@vibey`. `vibey-vscode batch` runs a folder of task files one at a time, resumably, from
  a terminal, and a task file's `paths:` keeps its commit to its scope. No `VIBEY_*`, `PG*`,
  credential or `postgres://` value reaches a model. The core is tested to 100% of lines,
  branches, functions and statements; a smoke test runs it in a real VS Code. Its CI job is not
  a required check yet, and Open VSX publishing is declared only, waiting on the operator's
  `OVSX_PAT`.
* **cli:** finding a project or an open gate no longer takes SQL. `vibey projects` lists every
  project, newest first, with its id, phase, cycle and open-gate count; `vibey gates
  [PROJECT_ID]` lists every open gate, oldest first, with its project, kind and prompt, and
  `answer with:` -- the exact `vibey answer` command that answers it. Both take `--json`
  (a projects array; `{"gates": [...]}`), the contract the VS Code extension reads, and both
  exit 0 on an empty list. How each gate kind is answered is declared once, in
  `vibey.cli.gate_answers`: a verdict or choice from the gate's own options, `--defaults` for
  the interview, `--raw '{"max_dollars": N}'` and the other grants with the number left to
  the person, `--raw '{}'` where any answer retries, and `--raw '<json>'` for the rest; a
  test fails when a gate kind is raised without an entry there. The repositories gain
  `list_all()` and `open_all()`, and the next-step hints, the README, the CLI reference and
  the greeter runbook point at `vibey gates` instead of a `human_gate` query
* **cli:** `vibey loops [--json]` lists the family's two loops (sub-doctrines 8.b and 8.c):
  `sovereignloop` (tier local; the default by canon 8.b) and `paidloop` (tier paid; declared
  only by canon 8.b, with claudeloop as its default). The canon is reported as the canon: the
  selector does not read a paid declaration yet. For each engine it shows all five efforts:
  the argv, the effort really achieved, and the model or what chooses it. It also gives the
  escalation ladder and a by-effort view. qwenloop's model is the one that actually reaches
  it: `QWENLOOP_MODEL`, else vibey's model only while `VIBEY_OLLAMA_URL` is set, else none.
  Each engine reports what it can take: images, files, pasted text or images, plugins and
  MCP. A value is `null` where the runner's own code shows nothing, and `evidence` names the
  proof wherever it shows something. Each engine also reports its `run` argv template and its
  `stop`, `wind_down` and `prompt` verbs. A prompt verb is listed only where the runner acts
  on it, so cursorloop lists none. Tests hold the template to `build_argv`, and
  read it and every effort flag and control against the runner's own Typer definition. The
  report adds where the events land, their envelope (one of three), and the environment
  names the engine reads (names only). The command needs no database and no network. A
  malformed setting exits 3, naming the setting and never its value. `EngineDescriptor` gains
  `affordances`, `controls` and `events`, all unknown by default. OpenCode is listed under its
  descriptor's tier with `repealed: true`, because 8.b repeals it, and is left out of every
  by-effort view. The document for one fixed environment is committed as
  `tests/cli/golden/vibey-loops.json`, and the suite fails when the output drifts from it
* **engines:** capabilities agree with what each runner's code backs, and a test ties them
  to the facts `vibey loops` shows. codexloop and agyloop claim a mid-run prompt, which they
  act on. qwenloop declares its `prompt` control, which its runner reads since #1133, and no
  longer claims attachments or web search. agyloop no longer claims web search. cursorloop no longer declares a `prompt` control, because its
  runner drops one unread. No job requires these capabilities, so engine selection is
  unchanged. A refused `VIBEY_OLLAMA_URL` is named without echoing its value

* **vibey_gh:** `vibey-gh slots corpus|calibrate|allowed` measure how many runs of one local
  model fit on a device at once, and `[local_models] concurrent_runs` declares it (sub-doctrines
  8.c and 8.j, ADR-0058). `calibrate` replays storm-shaped turns (`truncate: false`, so a prompt
  a slot cannot hold is refused, never silently cut) at N = 1, 2, 3, ... on a runner of its own
  beside an idle production runner. It samples wired memory, swap-ins and swap-outs, and
  residency every second, compares every answer with the one-slot answers, and stops at a
  broken bound or a plateau. Every completed step is checkpointed, so a sweep a reboot
  interrupts resumes. The evidence is keyed to a device fingerprint (hardware, memory,
  accelerator, OS, runner version, model digest, context window). `allowed` prints the number
  a queue may run here: the default `1` probes nothing, `"measured"` takes what this device's
  evidence supports, and a larger number is refused unless the device measured it inside every
  bound. Missing or stale evidence means one, said out loud, with a calibration requested. A
  step taken while another runner held a model is discarded, and a 200 with no `done_reason`
  counts as a failure, not an answer.
* **cli:** a project's budget can be added to, changed and removed after the project exists;
  until now nothing could change the caps `vibey new` set. `vibey budget [PROJECT_ID]` shows
  the caps, this cycle's spend against them and every change to them; `--all` shows every
  project, newest first; `--json` is the object the VS Code extension reads (`project_id`,
  `name`, `cycle`, `caps`, `spend`, `exhausted`, `history`). `vibey budget set
  [--max-cycle-dollars F] [--max-cycle-turns N]` and `vibey budget clear (--dollars | --turns
  | --all)` change `max_cycle_dollars` / `max_cycle_turns` in the project's config, the one
  place the brake reads them, and append one `BudgetCapChanged` event per changed cap
  (`field`, `old`, `new`, `by`, `account`) in the same transaction; a change that changes
  nothing records nothing. `--by NAME` lets a tool name itself, a label for the record with
  the account recorded beside it. A cap at or below the cycle's spend is allowed and the
  command says the next BUILD session will park a `budget_exhausted` gate, and it names any
  job already parked on one with the `vibey answer` that resumes it. The brake now reads the
  caps at every BUILD session instead of once when the worker starts, so a change binds a
  running worker's next session and an uncapped project can be capped without a restart.
  `vibey cost` reads through the same service, its output unchanged. The publication policy
  now names every kind it withholds (`WITHHELD_KINDS`) and a test fails on a kind classified
  nowhere; `BudgetCapChanged` is withheld from the public and the billing shard
* **storm:** `storm-queue.sh` asks `vibey-gh slots allowed` how many lanes may run at once,
  instead of the host-wide `pgrep` it hard-coded. It runs more than one only when this device's
  evidence says so, and calibrates itself when its queue empties and a calibration was
  requested, from its own lane records or, when none survive, its committed specs
  (`storm_turn_pool.py`).
* **vibey_gh:** the Discord announcement after a docs deploy now says what changed: `vibey-gh
  announce` posts one line per merged change, grouped Breaking / Added / Fixed / Other, capped
  at `[announce] max_changes` (default 8) with `…and N more` and a compare link, merge and
  release chores counted rather than listed, and the surface links last. The message is under
  Discord's 2000-character limit by construction and escapes every mention, link and markdown
  character a commit subject carries, and the payload sets `allowed_mentions: {"parse": []}`.
  The range is a position (sub-doctrine 10.g). Each `Release surfaces` run records its branch
  and release commit in its `run-name`, and a `Record the announced position` step records
  that Discord accepted the post and the position was read. The next announcement starts
  from there. A history that could not be read is announced as `unknown` and never recorded,
  so nothing is skipped; the first announcement, a force-push, or an exhausted window
  re-anchors and says so. A release announces its `CHANGELOG.md` section with the tag range. Configured by the new `[announce]` table; the inline heredoc is gone.

* **cli:** `vibey doctor` prints a `db-passwordless` line: `WARN` when the app DSN's database
  accepts a login with no password (trust or peer authentication) as the DSN's role or the OS
  user doctor runs as, on the DSN's host or a local socket. Any process running as that user,
  an engine session included, could then open the queue and the ledger without
  `VIBEY_PG_URL`. It never fails the command; SECURITY.md §5 now states this limit, and that
  the unwired container boundary does not address same-user access
* **storm:** the push-gate reaper no longer depends on the storm, or on everyone having
  moved off the old push recipe. `push_gate.py install-schedule` installs one reaper pass
  every `[push_gate] schedule_seconds` (90) as a launchd agent on macOS or a systemd user
  timer on Linux, rendered from tracked templates. `schedule-status` and
  `uninstall-schedule` go with it, and `--target cron` prints a cron line instead. A
  non-blocking reap lock makes overlapping passes safe. A bare-`mkdir` lock with no owner
  record is traced to its `git push` by process (the only push started within 5 s of the
  lock's mtime, in a declared worktree root, whose group holds only the push recipe) and
  judged by the same idle and ceiling rules, evidence first. Anything less certain is
  `unknown` and is never killed. `lane-publish.py` and `storm-snapshot.py` now push through
  `push_gate.py run` (new `--wait-timeout` and `--push-timeout`), a meta test fails any storm
  tool that pushes around the gate, and CONTRIBUTING.md gains "Pushing in this repository":
  the one recipe, `push_gate.py run -- git push …`

* **storm:** a hung push gate can no longer hold every other push hostage. After one push's
  pytest sat at 0% CPU for 39 minutes holding the storm's shared push lock, three layers stand
  in the way. No single test can hang either suite: `timeout = 300` (pytest-timeout, now in
  both dev extras) fails the test by name and the suite carries on, and `faulthandler_timeout
  = 240` dumps every thread's stack first; `tests/conftest.py` also dumps them on SIGUSR1,
  into `VIBEY_PYTEST_STACKS_DIR` when set. The push lock is code:
  `docs/plans/qwenstorm-3.0.0/tools/push_gate.py` `acquire` / `release` / `run -- git push …`
  / `status`, an atomic `mkdir` holding an owner record (pid, process group, branch, worktree,
  start time, uid), released only by its owner, at a declared path (`[push_gate] lock`). Its
  reaper runs first in every `storm-cycle.py` pass and acts only on a measured condition — the
  holder is gone; the push's own process group used under `idle_cpu_seconds` (2) over
  `idle_window_seconds` (600), sampled with `ps -o time` across passes; or it passed
  `wall_ceiling_seconds` (3600) — writing evidence (process tree, push-log tail, py-spy or
  SIGUSR1 stacks) before it SIGTERMs, then SIGKILLs, that group and nothing else. Each reap is
  one line in an append-only reap log, and the push reports `reaped: hang` (exit 124), never
  a test failure. `--dry-run` reports without acting (sub-doctrines 12.d, 12.e)
* **queue:** everything a queue guards is reaped by measurement (ADR-0056). Five conditions,
  each against a declared `[queue.reap]` threshold (rendered by the chart from
  `worker.queueReap`): (a) a hung handler -- the broker-wide `consumer_timeout` is now
  declared by the chart (`surfaces.rabbitmq.consumerTimeoutMs`, the image default of 30
  minutes) and vibey's own queues get a `consumer-timeout` of six hours by policy; (b) held
  work with nobody holding it, surfaced; (c) a poison job, parked with a `delivery_exhausted`
  gate once its attempts are spent, and a `delivery-limit` of 20 on vibey's quorum queues;
  (d) ready work nobody has taken for `stale_ready_seconds` (900), surfaced; (e) a dead letter
  on a queue vibey owns becomes a parked `bus.dead_letter` job with a `bus_dead_lettered`
  gate -- answer `--choice replay` or `--choice dismiss` -- and is never deleted; a queue
  vibey does not own, such as Plane's, is only surfaced. Every reap is a `QueueReaped` ledger
  event carrying the object, condition, measured value, threshold and action. The worker
  runs the reaper when idle, at most once per `interval_seconds` (60); `vibey queue reap
  [--dry-run] [--json]` runs it on demand and exits 1 when it could not read a source or
  verify the broker policy. In a cluster the bus is now composed from the chart's
  `VIBEY_BUS_*` environment even with no `vibey.toml`, so the reaper sees the broker at all.

* **vibey_gh:** `vibey-gh runner install|check|cleanup|uninstall` stands the sovereign review
  runner up from a new `[runners]` table instead of hand-written LaunchAgents (12.c). Its gh
  credential is a dedicated, file-based login in `~/.config/gh-runner` holding a fine-grained
  token with Administration read/write on this repository only; the supervisor refuses any
  other credential. Operator steps: `docs/runbooks/sovereign-review-runner.md`.

* **queue:** a job can be bumped to run next (ADR-0054). `vibey queue bump JOB` puts it
  after whatever is running — never interrupting it — behind anything bumped before it
  and ahead of all un-bumped waiting work, and pulls its unfinished dependencies forward
  with it; a dependency that can never finish refuses the bump. `vibey queue unbump JOB`
  takes it out of the lane, which is always the jobs bumped by name plus their unfinished
  dependencies, so nothing is left behind; it is refused while another named job needs it.
  A named job that ends cancelled or failed is swept out with what it alone pulled in by
  the project's next admitted bump or un-bump, recorded (a refused request changes
  nothing); a job this vibey cannot write -- an unknown phase or state -- is left in place
  with everything it still needs, and named, rather than refusing the request. The lane is
  derived through a dependency in an unknown state, so a job a live named job needs is
  never swept past it. `tests/meta/test_migration_drops.py` reads SQL as PostgreSQL lexes
  it -- comments, strings (`E''`, `U&''`, and literals joined by `||`), quoted names
  (`U&""` too), `DO` bodies and `EXECUTE` strings -- and catches every step that takes
  something from a running reader: a column dropped, renamed or retyped; a table, view or
  sequence dropped, renamed away or moved by `SET SCHEMA`; a table replaced under its own
  name without a column it had (known by replaying the migrations in order); and a type
  dropped or renamed, or an enum value renamed (`ALTER TYPE ... RENAME VALUE`), which fails
  an older worker's strict `phase` or `state` read. The ADR sentence must name the workers
  to drain against this migration or an `N.N.N` release, and not negate the drain.
  `vibey queue list [PROJECT]` shows the queue in claim order with every bump marked;
  `vibey design resume PROJECT --priority` enqueues the interview bumped. The claim orders
  `bump_seq ASC NULLS LAST` first (`migrations/0014_job_bump.sql`), so the order among
  un-bumped work is unchanged, and it now claims only jobs in a phase this vibey knows.
  Only the operator — the account owning the project's own `vibey.toml` — and the
  sources that file declares in `[queue.priority] sources`, run as that account, may
  reorder; every request, moved something, moved nothing or refused, is recorded on the
  ledger (sub-doctrine 12.j). `EnqueueRequest.priority` is removed, so a bump is the only
  way to reorder work; the KEDA scaler counts only jobs in a phase this release claims.
  The migration's index rebuild stalls claims until it commits, and during a rolling
  upgrade workers still on the previous release ignore bumps until they are replaced.
  **Upgrade note:** `migrations/0015_job_bump_named.sql` drops `job.bump_origin`, so every
  worker from a build before 0015 must be drained or replaced before 0015 runs; a worker
  still on such a build fails every job read once it commits. The orphans 0015 clears are
  not recorded on the ledger (ADR-0054, known gap).
* **vibey_gh:** `vibey-gh approve-check PR [--head SHA] [--approve]` enforces the delegated approver's grant
  by code (sub-doctrines 12.f, 12.j): it exits 0 only when every `[unattended_approval]`
  condition holds — live switch, author allowlist (`@codeowners` expanded), branch globs,
  `forbidden_paths` (whole-PR refusal), green gates, and an approving account that wrote none
  of the change — and prints every refusal otherwise. `switch_variable` and `switch_value` are
  now declared keys. `--approve` submits one approval pinned to the checked head, and only
  after every condition held. The `unattended-approver` agent runs it as `python -m vibey_gh.approval_check`
  (keeping the CLI off its trust path), first and to approve; its `gh api` grant is gone.
* **qwenloop:** an `edit_file` tool that replaces exactly one match; `write_file` refuses to
  shrink an existing file of 40 or more lines by more than half ([#346](https://github.com/the-vibey-project/vibey/issues/346))
* **qwenloop:** every `turn.completed` event records `started_at`, `ended_at`, `duration_ms`,
  `model_ms` and the model server's own timings; the managed server writes to `server.log`
  instead of `/dev/null`, and `meta.json` records the settings a run used, with its API key
  redacted (sub-doctrine 8.g) ([#382](https://github.com/the-vibey-project/vibey/issues/382))
* **vibey_gh:** `vibey-gh`'s PR automation is split into two workflows — `PR evaluate`
  (`pr-evaluate.yml`, publishes `PR evaluate / gate`) and `PR review` (`pr-review.yml`,
  publishes `PR review / gate`) — so a red gate names its failing task instead of hiding
  behind one ambiguous `PR automation / gate` check. The scan gate lists the failing
  checks in its title; the review gate certifies the exact-head review verdict; the merge
  train requires both.

#### Removed

* **engines:** **BREAKING:** the `opencode` engine and its runner `opencodeloop` are deleted.
  Sub-doctrine 8.b repealed OpenCode as an engine of either loop, and the operator ruled its
  code deleted. Gone: the `src/vibey_runners/opencode` tenant and the `opencodeloop` console
  script (the distribution now ships eleven); the `opencode` engine id, its descriptor,
  capacity classifier and event map; the OpenCode DESIGN/DECOMPOSE providers and
  `--provider opencode` on `vibey work` and `vibey worker`; and `opencode` from the default
  engine pool (`[engines] enabled` now defaults to `["qwenloop"]`), from the known engines,
  from the `VibeyProject` CRD's `spec.engines` enum, from the image, the CI tools matrix and
  the uv workspace, and from vibey-gh's default failover seats (now `qwenloop` alone; a
  `failover.toml` may still name any seat). A `vibey.toml` `[engines]` or
  `[engine_environment.engines]` entry, an `--engines` list or a `--provider` value that names
  `opencode` is now refused as unknown, and a `VibeyProject` that lists it in `spec.engines`
  no longer validates: remove it. Rows already stored with the engine id `opencode` stay in
  the append-only ledger and read back verbatim as an unrecognized engine id.

#### Fixed

* **engines:** the sovereign DESIGN and DECOMPOSE client is bounded end to end. Its context
  window (`num_ctx`) is sized to the prompt between `4096` and `VIBEY_OLLAMA_CONTEXT`
  (default `8192`), and an over-long ledger is elided in the middle rather than overflowing
  the window. Its output is capped by `VIBEY_OLLAMA_OUTPUT` (default `2048`). DESIGN and
  DECOMPOSE ask in bounded JSON mode instead of compiling a grammar that could stall
  generation, and an empty reply is retried once in JSON mode before it is refused. A
  measured fit is applied only to prompts within the shape it was measured on.

* **triaged delivery:** `scripts/triaged_delivery.py` no longer answers DESIGN gates or accepts
  a design on a person's behalf: they stay parked unless `--answer-design-defaults` opts in,
  and opt-in answers are recorded as `automation:triaged-delivery`. Each pass reaps expired
  ticket leases, retires tickets whose issue was closed, and resumes dispatched projects
  before selecting new work, so a parked project is driven again and published once DONE, as
  a draft pull request on a branch naming its issue and project. `triage_queue.set_state`
  failed on every call ("inconsistent types deduced for parameter $3") and now records the
  project it dispatched. See the [runbook](docs/runbooks/triaged-delivery.md).
* **ci:** the minikube smoke's ledger-guard probe passes each role's password to `psql`
  inside the postgres pod. Local connections authenticate with scram-sha-256 since #1142
  (sub-doctrine 10.j, ADR-0061), so the passwordless probe failed there and on every PR after it.
* **tests:** a test session whose database lock is lost no longer loses its databases to another
  session's reaper. Each test database's mark now names the process that created it and its
  machine, and the reaper keeps the database while that process is alive on this machine,
  whatever its lock says. On 2026-09-24 a patched `asyncio.sleep` ended one session's lock while
  it ran, and another session's reaper dropped its worker databases: 127 `database ... does not
  exist` errors in one run. A mark from another machine, or the first mark, still follows the
  lock alone, and a mark that cannot be read is never dropped.
* **qwenloop:** a follow-up sent with `qwenloop prompt` now reaches the model: the runner takes
  it at the next turn boundary, once and in the order sent, records `prompt.received`, and moves
  it to `control/ack`. It was written to the control inbox and never read, and control files are
  now named by the time they were sent, so they are read in order (#290).
* **ci:** the delivery estimate refreshes once an hour, and by hand, instead of on every push,
  pull request and issue event. Its pull request now runs every CI gate: the `[skip ci]` that
  let #1125 merge a ledger record, and break develop's paper-figure check with no check run,
  is gone.
* **tests:** a killed test run no longer leaves its databases behind for good. Each session
  now holds an advisory lock on its database for as long as it lives, and marks the database.
  Every run drops, in the background, the test databases that no live session holds
  (`tests/db_reaper.py`; `uv run python -m tests.db_reaper --dry-run` shows what would go).
  An unmarked database from an older harness is dropped only when no other test session is
  running, and a database with an open connection is always kept. On the first run, 1,141
  leaked databases, about 15 GB, were dropped from one machine.
* **storm:** the push-gate reaper, now on an unattended schedule, acts only on what it has
  checked (the independent review of #1105 and #1107).
  - **Kill safety.** The lock and the traced push are read again under the lock's mutex before
    any signal, so a push that ends while the evidence is written is never followed by a kill
    of the recipe's next command. `acquire` is judged by the caller's process group
    (`--pid $$`), not by the `$(...)` subshell that exits at once and got the lock released
    mid-push.
  - **Trust.** The owner record is checked field by field. A lock or record that is a
    symlink, another uid's, or malformed is untrusted and never acted on. The state directory
    is 0700, nothing is written or read through a link, and a push log is read only from the
    gate's own logs.
  - **Observed kills.** A kill is recorded only once the group is seen gone. EPERM means
    "not ours". `protected` matches the program, not the command line, and a group whose
    members cannot be read is never killed.
  - **Awake time.** Holds and idle windows are counted in awake time (CLOCK_UPTIME_RAW on
    macOS, CLOCK_MONOTONIC on Linux), with the boot id, so a laptop's sleep is never a hang.
    A reused holder pid is told apart by its start time.
  - **Shared locks.** The mutex and the reap lock sit beside the lock.
  - **Schedule health.** `schedule-status` reports the last exit, from `launchctl print` or
    `systemctl --user show`, and flags a stale `reaper.log`. `install-schedule` refuses a
    temporary directory, a linked worktree, a Python older than 3.11, or a value systemd
    cannot quote.
  - **Pushes around the gate.** `run --push-timeout` records its kill as a reap.
    `scripts/fleet/land.sh` now pushes through the gate, and an AST scan finds any push that
    goes around it.
  - **Ubuntu 26.04 LTS.** Its systemd and /proc paths are first-class (#1116).

* **vibey_gh:** a whole sovereign review's documents are bounded by their own
  `[pr_automation.fallback] max_document_chars` (default 120,000) and the window, no longer by
  the diff's `max_diff_chars`. This repository's two pages already took 59,607 of the diff's
  60,000, so a small README edit cut one, the review claimed the diff half alone, and every
  gate asked a human. Documents trimmed to the window are also no longer refused once the
  request's check codes are added, and a refusal whose body breaks off mid-read is still reported
* **notify:** a desktop notification's title and message reach `osascript` as arguments of a
  fixed `on run argv` script, never as AppleScript source. Only `"` was escaped before, so a
  model- or gate-written message ending `\" & (do shell script ...) --` ran a shell command.
  `notify-send` gets its text after `--`, and the notifier starts from the system basics
* **engines:** the worker's startup preflight and `vibey doctor --record` probe each engine
  with the project's `engine_environment`, so a credential the project declares for opencode
  or agyloop reaches the auth check and the conformance run, not only the session
* **vibey_gh:** the sovereign heartbeat is honest and no longer skips the pre-push gate
  (ADR-0060). `vibey-gh sovereign --beat` publishes only while GitHub lists a runner with the
  lane's label as online (read with the runner's own login) and the model endpoint answers;
  otherwise it pushes nothing, says why, and the heartbeat goes stale so the gate falls back
  honestly. It no longer pushes with `--no-verify` or a bare `--force`: the pre-push hook now
  recognises by its own rule a push that carries no code (`vibey-gh push-scope`: every ref
  outside `refs/heads/` and `refs/tags/`, every commit the empty tree with no parents), and
  the previous heartbeat is replaced by compare-and-swap. The timer is declared:
  `vibey-gh heartbeat install|status|uninstall` (also run by `runner install`/`uninstall`)
  renders a launchd agent on macOS or a systemd user timer on Linux, and refuses an
  interpreter, package or log under a temporary directory or inside a git work tree. The
  hand-written `vibey-local-authority` LaunchAgent that used to publish the heartbeat is
  retired.

* **queue:** the lease reaper is bounded (ADR-0056, closing ADR-0044 §8's latent gap). An
  expired lease whose attempts are spent is parked with a `delivery_exhausted` gate instead of
  re-readied, so a job that kills its worker on every attempt is no longer claimed forever;
  one attempt is refunded, so each answer buys exactly one more delivery. Every reap is now
  recorded on the ledger in the same transaction as the row it moves.
* **queue:** the post-merge review of #1108 (ADR-0056, amended). The answer to a queue gate
  (`attempts_exhausted`, `delivery_exhausted`) is no longer read as the job's own gate answer,
  so a reaped REVIEW job is no longer finished as "declined". The broker policy is two
  policies (`vibey-reap` on quorum queues, `vibey-reap-classic` on classic), and "verified"
  now means every owned queue carries its policy. A surfaced condition is recorded once for the
  fleet, not once per process, and recorded cleared when it ends; broker sightings are
  untrusted. Claimable, unclaimed work is measured in every project, and a bump no longer
  resets its age. One broken lease row no longer blocks the rest, and a failing reap no longer
  kills the worker. A dead letter is parked once whichever project reads it, past the first
  100, and replay is offered only into a queue vibey owns. `[queue.reap]` refuses an owned
  pattern that matches everything or a foreign queue, and an out-of-range grace, peek limit,
  priority or consumer timeout; a malformed `[queue.reap]` fails startup instead of being
  skipped. `[bus] url` refuses embedded credentials, and broker errors no longer carry the
  password.

* **qwenloop:** a model request waits `idle_timeout_seconds` (default 900; 0 waits
  indefinitely) instead of a hard-coded 300 s ([#345](https://github.com/the-vibey-project/vibey/issues/345))
* **qwenloop:** an HTTP 500 "error parsing tool call" no longer ends a run: the turn is retried
  up to three times with a correction, each retry recorded as `turn.retried` ([#386](https://github.com/the-vibey-project/vibey/issues/386))
* **qwenloop:** one empty model reply (no tool call, no text) no longer ends a run. It is
  retried with a neutral nudge up to `max_empty_reply_retries` consecutive times (default 2,
  `0` restores the old behaviour); each retry is a new model call that spends a turn of
  `max_turns`. Every empty turn writes a `turn.empty` event with its `finish_reason`, token
  counts, whether the reply carried a reasoning field, the reasoning's length, and an excerpt
  of its start capped at `empty_reply_reasoning_excerpt_chars` (default 400, `0` records none),
  marked when truncated and recorded as data only. Every tool call writes a `tool.call` event
  with its name and arguments before the tool runs; each argument value is capped at
  `max_recorded_argument_chars` (default 200), so file content is never recorded whole. The
  `failed` event now names one reason — `empty_response`, `turn_limit` or
  `invalid_completion_claims` — with the run's `turn` and `max_turns`, and `meta.json` records
  `max_turns` and every recording cap. `ChatChunk` gains a `ChatChunkInterface` seam, which
  the runner and the `InferenceServer` port now depend on (ADR-0016)

#### Documentation

* **canon:** sub-doctrine 9.e, for the operator's ratification: the project and its engine are
  **vibey**, and every app and interface a person uses is **krypton**, with the krypton-84 atom
  as its emblem (ADR-0065). The canon names exactly four names: `vibey`, `vibey-engine`, `krypton` and
  `krypton-app`. Two packages publish, `vibey-engine` and `krypton-app`, each from its own workflow.

### From 2.0.0 (2026-09-21)

#### Added

* **qwenloop:** local Qwen storm execution now preserves tool context, emits explicit
  completion and verdict markers, and supports audible desktop notifications.
* **governance:** Convergence-Driven Development (CDD), evidence-bounded status, and
  the software-organism model are documented in the research paper, guides, doctrine
  corpus, and architecture decisions.
* **paper:** the tracked Qwen storm record and reproducible evidence extractor now
  keep the paper's operational claims tied to repository data.

#### Fixed

* **qwenloop:** unknown verdict-tool failures no longer terminate a run without a
  structured terminal record.
* **conformance:** existing scratch repositories receive the local Git identity
  required for savepoint commits on every run.
* **notifications:** outbound webhooks reject private destinations and redirects, and
  failed configured deliveries are reported to the worker instead of being swallowed.

### From 1.5.0 (2026-09-19)

#### BREAKING CHANGES

* **packaging:** one distribution, one version — `pip install vibey` now delivers the whole
  family. The `vibey` wheel carries every workspace tenant (`claudeloop`, `codexloop`,
  `cursorloop`, `agyloop`, `qwenloop`, `vibey_runners`, `vibey_gh`, `vibey_skills`,
  `vibey_bootstrap`) and puts every one of their console scripts on `PATH`. The nine
  separate PyPI distributions are gone — `pip install claudeloop`, `pip install vibey-gh`
  and the rest no longer resolve, and nothing in this repository asks an index for a family
  package any more. The tenants remain separate workspace members with their own
  `pyproject.toml`, version, Python floor, tests and gates (ADR-0021, ADR-0022); what ended
  is separate *publication*, not separate projects. Extras move with them:
  `claudeloop[voice]` becomes `vibey[voice]`, `vibey-bootstrap`'s Azure core becomes
  `vibey[azure]`, and its ~40 per-feature extras are reached through one
  `vibey[bootstrap-all]` aggregate; `vibey[skills]` stays as an empty alias. The published
  Python floor is now 3.12 for everything, so the 3.10 and 3.11 floors the tools used to
  publish cease to exist as shipped artifacts even though CI keeps testing them
  ([ADR-0037](docs/architecture/decisions/0037-one-distribution-one-version.md))

#### Bug Fixes

* **db:** replicas that start together no longer race to apply the same migration. Every
  `build_app()` — every worker start and every CLI command that opens the queue — applied
  pending migrations with no lock, so pods brought up together by a KEDA scale-out or a Helm
  rollout each read the same applied set and ran the same migration; on a fresh database even
  the `schema_migration` bootstrap collided on the catalog. The new `PostgresMigrator` holds a
  session-level Postgres advisory lock (key `sha256('vibey.migrate')`, derived as ADR-0029
  derives the integrate key) from before it reads the applied set until the last migration has
  committed, and releases it in a `finally`: one process migrates, the rest wait and find
  nothing to do. The wait is bounded by `VIBEY_MIGRATION_LOCK_TIMEOUT_SECONDS` (default `300`,
  `0` waits indefinitely); when it runs out the start fails with `MigrationLockTimeout` naming
  the backend pid that holds the lock, and a value that is not a usable number of seconds fails
  the start before the pool opens rather than falling back. `apply_migrations` remains as a
  façade with the default wait (#114)
* **gh:** `vibey-gh promote` rewrites a reused promotion pull request's title and body from
  the current derivation instead of leaving them as the run that opened it wrote them
  (#235). #231 kept reading `chore(release): 0.8.0` and "5 file(s) differ" while it
  proposed a 178-file 1.0.0. The body now opens with a `vibey-gh-promotion` record of the
  version the pull request was opened at, says when that differs from the version it now
  carries, and says the merge publishes nothing only when the version equals the release
  branch's. An edit refused over Projects (classic) falls back to the REST endpoint; a
  refresh that fails is a note, not a failed promotion.
* **cluster:** `vibey doctor --cluster` passes a default chart install again. Since the one wheel
  put every runner on `PATH` (ADR-0037), `engine-auth` judged all four paid engines in every pod
  and failed the default `--provider scripted` install, which mounts no keys; `cluster-smoke`
  deploys exactly that install but never runs the preflight, so CI did not notice. The check now
  judges the engines the worker is told to use: `doctor --cluster` takes the worker's own
  `--engines` and `--provider` (chart `worker.engines`, `worker.provider`), requires each of those
  to be on `PATH` with an API key, and with neither reports, as a pass, which engines in the
  worker's default pool have a key — so a default install says plainly that no engine-driven job
  can run. Either flag without `--cluster` exits 2. The check and the sweep behind it are classes
  with declared interfaces (ADR-0016)
  ([#121](https://github.com/the-vibey-project/vibey/issues/121))
* **docs:** the Kubernetes guide, runbooks 05 and 16, `values.yaml`'s header and ADR-0025's status
  stop saying engines do not ship in the image; runbook 16's separate engines image is recorded as
  moot and its remainder narrowed to Phase 0 (codexloop needs an external `codex`; `claudeloop
  doctor` looks for `claude` on `PATH` only, not the copy `claude-agent-sdk` bundles). qwenloop's
  orphaned `deploy/docker/Dockerfile` — built by nothing, keeping `pip`, no fixed uid — is deleted;
  `docker run --entrypoint qwenloop <vibey image>` runs it
  ([#121](https://github.com/the-vibey-project/vibey/issues/121))
* **deploy:** the KEDA ScaledObject counted claimable jobs across every project, while a worker claims only its own (`JobRepository.claim`, `j.project_id = $3`), so another project's backlog scaled up workers that could never claim it. The query is now scoped to `worker.project` when set, and otherwise to the newest project, by the same `ORDER BY created_at DESC` the worker binds with. The ScaledObject's name and labels are unchanged. `worker.project` is validated as a UUID at render time, since it now reaches SQL. `tests/infrastructure/db/test_keda_scaler_query.py` runs the rendered SQL from the goldens against the real schema and asserts it counts exactly what `JobRepository.claim` can take (#121)
* **gh:** `vibey-gh forge-snapshot --out DIR [--classes …] [--since MOMENT|resume]`, a
  read-only capture of a GitHub repository's own state into plain files the project owns
  (#136, slice S1). Issues, comments, change requests, reviews, review comments, labels,
  milestones, releases with their asset manifests, and tags each go to `DIR/<class>.jsonl`
  as append-only `vibey.forge-record/1` records: the forge's JSON verbatim in a forge-neutral
  envelope, sealed with a SHA-256 over the vibey ledger's own canonical form and hash-chained
  to the record before it. `DIR/manifest.json` gives every class's status, counts, chain head
  and resume cursor, and names every artifact class it does not capture with the reason. A
  class the forge could not be asked about is recorded as `could-not-look` and never written
  as empty. `--since` resumes and continues every chain; content already recorded is never
  written twice, so a rerun appends nothing. Nothing is written to the vibey ledger yet: that
  writer (S4) needs #114. Schema: `src/vibey_tools/gh/docs/forge-snapshot.md`
* **worker:** a heartbeat that fails no longer throws away finished work or kills the worker. `_heartbeat_forever` caught only `CancelledError`, so a pool timeout or a Postgres failover ended the task with the exception stored; `run_once` re-raised it from its `finally`, `_settle` never ran — a session that had succeeded was never acked, its lease expired and another worker paid to redo it — and the exception took the worker process down with every parallel drive loop in it. A beat that raises is now said as `job.heartbeat_failed` at warning and retried at the next interval; a beat the queue refuses is said once as `job.lease_lost` and the loop stops beating. The per-kind lease extension right after the claim is guarded the same way and carries on at the default lease. The settle writes stop discarding their answers too: an `ack`, `nack`, `grant_attempts` or `park` refused by the lease guard is said at warning as `job.ack_rejected`, `job.nack_rejected`, `job.grant_rejected` or `job.park_rejected`, the way `job.defer_rejected` already was, and a refused grant skips the nack that would otherwise have failed the job outright. `WorkerLoop` gains its declared seam, `application.interfaces.WorkerLoopInterface` (ADR-0016) ([#211](https://github.com/the-vibey-project/vibey/issues/211))
* **gh:** `[install] pin_version` pins adopters again. From 1.0.0 `vibey-gh install` rendered a floating `pip install --quiet vibey` for every repository that was not `vibey` itself, so the ten adopters that set the key lost their exact pins without a word. The pin is now the release `vibey-gh` runs from: the repository's own `[project] version` where it IS `[install] fallback_package` (unchanged, so vibey's own workflows render byte-identically); otherwise the installed `fallback_package` release that provides the running `vibey_gh`, read from its metadata, so `uvx --from vibey==X.Y.Z vibey-gh install` renders `"vibey==X.Y.Z"`. An editable or other source-tree install names no release, so it still floats, and `install` and `check` now print a `notice:` saying why. The resolution sits behind `FallbackPinResolver` and `InstalledDistributions`, each with its interface beside it (#259)
* **gh:** the managed `commit-msg` hook now carries a refusal from the project's own chained `commit-msg.local` out as its exit status. It chained with `[ -x … ] && "…"` and runs without `set -e`, so a project hook that rejected the message was ignored and the commit went ahead. `pre-push` already propagated the status and now says so explicitly with `|| exit $?`
* **gh:** the `Provenance` workflow takes its promotion shortcut, which skips the per-commit trailer audit, only when the pull request's head repository is this repository. It had matched branch names alone, so a fork pull request from a branch named like the integration branch into the release branch skipped the audit of its commits. The head repository reaches the script through `env:` as `HEAD_REPO`/`THIS_REPO`, never inline
* **gh:** every `python3` the managed hooks start runs with `PYTHONSAFEPATH=1`, so the top of the working tree is never on the import path and a checked-out branch's own `vibey_gh/` package is not imported and executed in place of the tool. A declared `[install] self_source` still runs, through `PYTHONPATH`. These three change the rendered hooks and `provenance.yml`: adopters see them "out of date" until they re-render with `vibey-gh install`
* **engines:** the per-cycle turn cap (`max_cycle_turns`) now counts real turns. `chatter.assistant` mapped to `TurnCompleted` next to `turn.completed`, so claudeloop and agyloop, under their default `log_chatter=summary`, parked a cycle as `budget_exhausted` at about half its configured turns. Every qwenloop `text_delta` counted as a turn as well. Chatter and stream deltas now map to a new `TranscriptRecorded` event kind, which stays in the ledger for replay but is never counted. qwenloop now writes one `turn.completed` per model call, its only event that counts as a turn, and `chatter.prompt` no longer duplicates `TurnRequested`. codexloop's `turn.failed` still counts, once, as a turn attempt. Dollars were never double counted (#266)
* **engines:** vibey read claudeloop's capacity only as a `{"state": …}` mapping, but
  claudeloop writes the class name (`"capacity": "CreditsExhausted"`), so every real
  claudeloop capacity payload classified as `Available`. Both shapes are read now, and
  `BackendMisconfigured` is terminal (`AuthenticationFailed`), never credits (#236)
* **gh:** a mention on a pull request can now reach the "act" path at all. `vibey-gh
  conversation` decided pull-request-ness from `isPullRequest`, a field `gh issue view` does
  not serve (it rejects it), so every thread read as an issue and a trusted request was
  never allowed to change a file. It is now read from the thread's `url` (`.../pull/N`), in
  one place, `ConversationThread.is_pull_request` (#145)
* **gh:** a mention in an inline pull-request review comment is the comment evaluated. Review
  comments are not in `gh issue view`'s thread, so the command silently fell back to the
  newest issue-level comment and answered that instead. The ID is now resolved through the
  pull request review API and checked against the pull request; an ID that names nothing
  fails the command with a clear message rather than answering a different comment. A review
  comment's briefing also carries the file, line and diff hunk it was written on (#145)
* **agyloop:** `agyloop run` and `agyloop resume` exit 75 (`EXIT_WIND_DOWN`) with `Wound down:` when the run wound down on purpose, instead of `Run failed:` and exit 1. vibey's BUILD handler starts the no-loss handoff only on exit 75, so an agyloop wind-down could never reach it. The mapping lives once, in `agyloop/cli/run_outcome.py` behind `cli/interfaces/`, and the runner and CLI now share one `WIND_DOWN_REASON_PREFIX`. It is inert until agyloop's bootstrap enables a wind-down policy and wires the marker and stop-summary writers (#208)
* **hooks:** a commit or push made from a linked git worktree now runs the pre-commit framework's gates. Before this fix it ran none of them and said nothing. The tracked shims `.githooks/pre-commit`, `commit-msg.local` and `pre-push.local` looked for the framework's hook at the literal `.git/hooks/<stage>`. In a worktree `.git` is a file, so that path never exists and each shim exited 0 without a word. The push went out with no test suite, mypy, import-linter, coverage gates, bandit or pip-audit. All three shims now hand over to one helper, `.githooks/framework-hook.sh`. It resolves the hook through `git rev-parse --git-common-dir`, which is where `pre-commit install` writes. `--git-path` would not work: it honours `core.hooksPath` and resolves back to `.githooks`. When the repository declares the framework but its hook for a stage is not installed, the helper warns and names that stage, and the commit or push still goes ahead. The declaring config is `VIBEY_FRAMEWORK_HOOK_CONFIG`, which defaults to `.pre-commit-config.yaml`. The helper also stops passing the `GIT_DIR` that git exports to a worktree's hooks (a plain clone's hooks get none) when it names the repository git would find anyway. The first gated push from a worktree showed why. The suite inherited that `GIT_DIR`, and `vibey.application.conformance`'s scratch `git init` rewrote the shared git config to `core.bare = true`, which broke the main checkout, while its `git commit --allow-empty` landed on the pushing branch. `tests/meta/test_githooks_reach_the_framework.py` drives the real hooks through `git commit` and `git push` from a main checkout and from a linked worktree, and reproduces that damage to prove it can no longer land (#282)
* **tests:** the chaos test counts *committed* executions (acks that returned `True`) and asserts 500 committed, none twice and none lost. It used to log every execution before the fenced ack and ignore the result, so on a loaded machine, where claim-to-ack outlives the 150 ms lease, at-least-once redelivery read as double execution. The raw count is still printed, and the lease is unchanged. `tests/infrastructure/db/conftest.py` and `tests/contracts/conftest.py` now read `VIBEY_TEST_DATABASE_URL` inside a fixture rather than at import, so `pytest tests/infrastructure/db -n 4` gives each worker its own database instead of one shared `vibey_test_main_main`. A serial run or an xdist controller now names its database per process (`vibey_test_main_<pid>_<hex>`), so parallel checkouts no longer terminate and drop each other's database (#262)
* **gh:** `vibey-gh install` no longer fails with a traceback, after writing every file, on a machine without the GitHub CLI; the secret check degrades to the notice `gh not found; skipping secret/permission checks` (#264)
* **gh:** `python -m vibey_gh` now runs the CLI; the package had no `__main__` module (#264)
* **gh:** the docs and the config comment for `[issue_automation] fallback_enabled` now give its real default, `true`: #277 turned both local fallbacks on by default under sub-doctrine 8.a and left them saying "off" (#264)
* **gh:** `vibey-gh doctor` no longer fails every repository on the starter config (`[install] workflows = ["provenance.yml"]`). The missing-gate check is an error only where `pr-automation.yml` or `merge-train.yml` is installed; a repository that declines both gets an `info` note (#264)
* **gh:** the sub-doctrine 4.a social-signals section now actually reaches the published site: `release-surfaces.yml` ran the inject step before `properdocs build` created `channel-site/`, so it injected nothing on every deploy (#264)
* **gh:** the vibey-gh docs now name the local lane's runner by its key, `[pr_automation.fallback] runner_label`, and its default `vibey-local`, instead of `vibey-local-gh`, which is only vibey-gh's own setting (#264)
* **repo:** the absorbed tenants no longer carry the standalone automation they arrived
  with (#189). 155 inert files are gone — 117 under the seven non-gh tenants' `.github/`,
  31 tenant `.githooks/` files and 7 tenant `.vibey-gh.toml` — none of which GitHub or git
  ever acted on here, and nothing in CI depended on (ADR-0022). 43 of those workflows asked
  an index for `vibey-gh==X.Y.Z`
  84 times, against ADR-0037 Decision 2; and because vibey-gh stops at the nearest
  `.vibey-gh.toml`, any `vibey-gh` command run from inside a tenant loaded that tenant's
  stale standalone config instead of the repository's. `src/vibey_tools/gh` keeps its own,
  which is drift-gated.
* **design:** a research topic the sovereign provider cannot source now parks a
  `research_evidence` human gate on its first attempt, naming the topic, the evidence
  file it wants and `VIBEY_EVIDENCE_DIR`. It used to fail as a generic error, retry six
  times with backoff, and then park an `attempts_exhausted` gate asking for more attempts
  that could never succeed. `SovereignResearchUnavailable` moved to `vibey.domain.errors`
  so the handler can catch it (#115)
* **domain:** phase timing, the measured history a time-and-cost estimator needs (#88). A
  pure projection, `PhaseTimingProjection` in `domain/phase_timing.py`, reads one project's
  ledger and reports every phase visit: the `PhaseTransitioned` that entered it and the one
  that left it, ordered by `seq`, the wall-clock time between them, and what the visit spent
  by the budget brake's own rule, now published in the domain as `LedgerSpendRule`. Visits
  roll up per `(cycle, phase)`, because a phase can be visited twice in one cycle. The
  projection predicts nothing, and it never passes a guess off as a measurement. An open
  visit has no duration. A visit whose recorded clocks run backwards is clamped to zero and
  flagged `clock_skewed`. A visit whose entry the range never saw is flagged too. Only a
  visit that is none of these counts as `measured`. Spend that no visit can own is reported
  as `unattributed` instead of being dropped. There is no turn count: engine translation
  writes more than one `TurnCompleted` per real turn, so the projection reports
  `turn_completed_events` with a caveat beside it
* **ci:** root CI now runs each workspace tenant's own static gates (#263). Until now the `tools` matrix ran only the runners' suites and coverage floors; their `mypy --strict`, `lint-imports` and `bandit` lived only in nested workflows, which GitHub never reads. A row's new `static` key runs them from the tenant's directory, against its own configuration, on its floor row: agyloop, claudeloop (on 3.10, plus its skill-frontmatter check), cursorloop, qwenloop, vibey-runners-common (a new static-only row) and vibey-bootstrap (its own pre-commit hook's mypy and `bandit -ll`). codexloop gets its own full matrix back: every gate on ubuntu and macOS, 3.12 and 3.13. A `docs` key restores the strict docs builds that agyloop, codexloop (properdocs) and vibey-skills (mkdocs, with its page-count check) ran in their own CI. `tests/meta/test_tools_matrix_covers_every_package.py` derives from each tenant's pyproject which gates it configures, and fails when no CI command runs one
* **runners-common:** `lint-imports` had never evaluated either of vibey-runners-common's contracts. `root_package = "vibey_runners.common"` is not top-level, so grimp raised NotATopLevelModule and lint-imports exited 1 before evaluating anything. It is now rooted at `vibey_runners`, and both contracts catch a planted violation (#263)
* **imports:** the `interfaces-declare-only` contract bound nothing inside `vibey.application`: `application/interfaces` could import `worker`, `job_dispatcher` or any other consumer, and the contract still reported KEPT. It now forbids `vibey.application.*`, with `design` and `dto` allowed as the vocabulary seams name. The new `tests/meta/test_import_contracts_bind.py` fails any import-linter configuration in the tree that has a dotted root, a forbidden module overlapping its source (the parent-package form that skips every pair), or a forbidden module that does not exist (#263)
* **skills:** `tools/check_links.py` checked none of the 179 repository links in vibey-skills' Markdown. It matched only `/blob/main/` and resolved paths against the skills folder, while every self-link is monorepo-relative and points at `develop`. It now matches any ref: a long-lived branch named in the root `.vibey-gh.toml` `[branches]` resolves against the repository root, and any other ref is reported rather than skipped. It is a class with an interface beside it (ADR-0016), and new unit tests cover it (#263)
* **docs:** the image contracts are named rather than counted in `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `CONTRIBUTING.md`, the `vibey-quality-gates` skill in all four agent trees, ADR-0019, runbook 05 and `docs/project.mmd`. Every one of them said four; `ci.yml` has had five since #234 (#263)
* **paper:** `docs/paper.md` is now the family's one paper. It absorbs the theses of the runner, `vibey-gh`, `vibey-skills` and `vibey-bootstrap` papers (checked against the code, which had drifted from several of them) and drops the "companion paper" framing. A new section, *Production rate and governance*, states the measured regularity behind #192 — on one machine, successful throughput stayed between 0.99 and 2.00 generations per minute while offered concurrency rose sixteen-fold — as a band, not a constant or a law, with its modulators, the zero-shortfall time-to-completion it predicts, and what would falsify it. The 61-generation, `1.4 ± 0.25`/min figures it replaces matched nothing in the tracked stress record. `scripts/paper_evidence.py` recomputes every number from the record and git history, and `tests/meta/test_paper_renders.py` guards the renderer's line-at-a-time rule, which had printed three of the old paper's formulas as literal TeX ([#192](https://github.com/the-vibey-project/vibey/issues/192), [#155](https://github.com/the-vibey-project/vibey/issues/155))
* **gh:** the automation-bootstrap recovery path could never merge. It waited on six
  literal check names — `Documentation contract`, `Provenance`, `Build`, `Lint`,
  `Analyze Python`, and the parity check — five of which never report here, and `Build`,
  `Lint` and the parity check came only from vibey-gh's own hand-written workflows, so the
  emergency path failed closed for every adopter exactly when it was needed. Its scope check
  assumed the standalone layout too, and `gh pr diff` reports repository-root paths, so
  every `src/vibey_tools/gh/…` file was refused. Both are now rendered from configuration:
  the gates are `[rulesets.integration] required_checks` less
  `[pr_automation] ignored_checks` and the gate the path routes around (`["gates"]` here),
  and the scope is anchored at `[install] self_source`. Still fail-closed — an empty list,
  an absent gate or any red check refuses the merge, and the error names what is absent
  ([#214](https://github.com/the-vibey-project/vibey/issues/214))
* **briefing:** the deterministic floor brief carries every decision the no-loss gate still
  counts open. It chose decisions by the decision log's `superseded_by`, which records whether
  an id was EVER named by a supersede, whatever the order, so a decision recorded after the
  supersede naming it -- or reinstated after being superseded -- was dropped while R3, which
  reads `open_items`, still required it: the floor that is lossless by construction failed its
  own gate, so a handoff through `DeterministicBriefProducer` (the production default) spent
  its three STRICT attempts on the same brief and escalated to full-transcript mode. It now
  takes the ids from `open_items` and only the wording from the log. Found by the widened
  no-loss suite
  ([#213](https://github.com/the-vibey-project/vibey/issues/213))
* **gh:** the PR automation gate can now say "local fallback found a blocking defect". The
  `review-fallback` job counted its findings but never declared the count as a job output,
  so the gate always read an empty string and reported every local decline as "could not
  complete the review", pointing away from a finding that sat in the job log. The paid
  review job's `findings` output, declared but never written, is now written too (#133)
* **ledger:** ledger readers are forward compatible with event kinds a newer vibey wrote. Every reader parsed `event.kind` with `EventKind(...)`, a closed enum, so during a rolling upgrade or after a rollback one row of a new kind (#270's `TranscriptRecorded` is the first) raised `ValueError` in every older worker that read the project, and the fleet died one lease at a time. Now the shared `EventRowMapper` reads an unknown kind as `UnrecognizedEventKind` carrying the stored text: kept in every range, in the full ledger handed to the next engine (byte for byte what a newer vibey writes) and in `digest_range` (R6 unchanged), skipped by every projection, the gate, the budget brake and the dashboard, and never written. `vibey ledger show --kind` and `vibey ledger search --kind` match a kind they do not know exactly as written and say so on stderr; `EventKindResolver(accept_unrecognized=False)` keeps the old refusal. Must land before #270 and any other new `EventKind` member (#275)
* **domain:** forward-compatible readers for closed vocabularies across database columns. Readers of `engine_id`, `phase`, `provenance`, `job.state`, and `circuit` parse rows into enum members or `UnrecognizedValue` instances rather than crashing with `ValueError` on rows written by newer versions. Older workers keep unrecognized values in storage without mutation and skip domain projections that require known semantics, while writers remain strictly validated. Must land before #281 adds `claudeloop-local` (#287)
* **claudeloop:** `claudeloop resume` exits 75 on a deliberate wind-down, as `run` always
  has, instead of printing "Run failed" and exiting 1 — a supervisor could not tell a
  handoff from a failure without parsing text. Both commands now share one exit-status map
* **claudeloop:** `doctor` no longer fails a machine with no `claude` on `PATH`: it falls
  back to the CLI bundled inside claude-agent-sdk, which is the one the SDK launches anyway,
  and uses it for the login and MCP checks too (#121, slice S1b)
* **claudeloop:** a model the backend does not have (`model_not_found`, on any backend) now
  ends the run with exit 78 instead of re-sending the turn until the turn budget ran out
* **build:** `build.decompose` can no longer enqueue part of a plan. The fan-out used to enqueue items one transaction at a time and only noticed a forward dependency, or a cycle, on reaching it, with every earlier item already committed; a retry then asked the producer again and could orphan or duplicate them. The whole plan is now judged before anything is enqueued (`DecompositionPlanner`, which also refuses dependency cycles and names each one), a sound plan is put into dependency order instead of being refused for its listing order, and the fan-out is one transaction through the new `JobRepository.enqueue_batch`, whose requests name in-batch dependencies by idempotency key (`EnqueueRequest.depends_on_keys`). A replay after a crash mid-batch writes exactly one job per item; a replay after the commit returns the committed fan-out without asking the producer for a second plan (#265)
* **build:** a capacity rejection during `build.verify`'s diff review now defers the job as capacity instead of being discarded. `run_and_record` reported `capacity_rejected`, but the verify handler never read it and judged the run on its verdict alone — so a reviewer out of capacity either failed as `WORK` (burning an unrefunded attempt, up to the `attempts_exhausted` park, while `RotationRecordingHandler` left the exhausted engine's circuit closed and kept handing it the same job) or, with a completing verdict in the same run, approved the item outright — the non-negotiable "a capacity rejection always outranks a completion claim" broken both ways. It now returns `Defer(capacity=True)` after `capacity_backoff` (a constructor keyword defaulting to 5 minutes, exactly as on `build.implement`), before any repair finding is resolved or any independence waiver is written, and `BuildVerifyHandler` takes a required `clock` ([#215](https://github.com/the-vibey-project/vibey/issues/215))
* **cli:** `vibey cost` prints the budget caps the brake actually enforces. It read a `budget`
  table that nothing writes and printed $40.00 per cycle and $250.00 total whatever the
  project's `--max-cycle-dollars` was, and took its spend from `engine_health`, which reads
  $0. It now shows the stored `max_cycle_dollars` / `max_cycle_turns` (or `none (uncapped)` /
  `none`) through `LedgerBudgetSource.caps_from_config`, the one parser the worker's brake
  also uses, and the cycle's ledger spend (DESIGN included) from the brake's own sum. The
  lifetime cap line is gone because nothing enforces one, and the per-engine count is labelled
  `selections`, not `turns`. The shared parser also stops reading a stored `true` as a
  one-turn or one-dollar cap ([#210](https://github.com/the-vibey-project/vibey/issues/210))
* **engines:** engine health records what each engine spent and when it failed. The cost
  column that `vibey engines`, `vibey status` and the dashboard show read $0.00 forever,
  because `record_selection` took a `cost_usd` its one caller never passed. Each
  `build.implement` and `build.verify` job now writes through a per-job `SpendMeteringLedger`
  that forwards every event unchanged and sums spend by `LedgerSpendRule`, and
  `RotationRecordingHandler` charges the total to the selected engine with the new
  `EngineHealthService.record_spend` however the job ends, even if its handler raises. The
  column is BUILD-session spend and accumulates across cycles; `vibey cost` keeps the cycle
  total on the ledger and now labels the per-engine rows `BUILD sessions, all cycles`.
  Failures were half-missing too: an incomplete run's non-zero exit is now attributed by the
  adapter (`attribute`), so a runner killed or timed out (137, -9, 124) is an `ENGINE`
  failure where both handlers hard-coded `WORK`, and the new `record_failure` opens the
  circuit after 3 consecutive failures (`EngineFailurePolicy`, configurable) while setting
  `probe_next_at` (5 minutes, doubling to 30), so the engine half-opens for a probe rather
  than leaving rotation for good. `LedgerBudgetSource` now applies `LedgerSpendRule` instead
  of its own copy, and the shared rule no longer counts a `bool` as a dollar or a turn
  ([#209](https://github.com/the-vibey-project/vibey/issues/209))

#### Features

* **gh:** the book is a paperback interior, not a printed web page (#162). `book-print.html`
  now mirrors its margins with the gutter on the binding side, prints a page number at the
  foot of every body page and none on the front matter, carries each chapter's title as the
  running head of its recto pages (its nav section's on the verso), opens every nav section
  with a part page, and sets justified, hyphenated text in the book's declared language with
  widows and orphans held to three lines. The contents — printed and EPUB — is grouped under
  the nav's own section headings at any depth, where it used to be one flat column that
  dropped Guides, Reference, Architecture > Decision records and Governance; chapter titles
  lose YAML quotes and markdown backticks. The EPUB gains `dc:date`, a landmarks navigation,
  `xml:lang` on every document, and a `dc:identifier` that is the same for the same book on
  every build instead of a fresh random UUID. Every physical dimension — trim, margins,
  gutter, type size, leading, font stacks — is a `vibey-gh book` flag defaulting to the
  standard KDP 6x9in interior, and the 0.5in default gutter is documented against KDP's
  page-count tiers.
* **gh:** the clean-repo survey asks its forge through a forge-neutral adapter, the second
  slice of the platform abstraction (#138). `vibey_gh.forge` names what vibey-gh talks
  about in any forge's terms (`ForgeKind`, `ForgeRepository`, `ChangeRequest`,
  `ForgeComment`, `CheckResult`, `ForgeRelease`, `ForgeLabel`, `ProtectedRef`), and
  `vibey_gh/interfaces/forge_adapter_interface.py` declares the verbs, each answering
  `(value, problem)` so a forge that could not be asked never reads as one that said
  "nothing". `vibey_gh.forge_github.GitHubForge` implements them on the `gh` transport, and
  `vibey-gh tidy` and `check --ci` now read the open pull request heads and the releases
  through it, with the same `gh` argv and working directory, which before/after tests prove
  through one fake `gh`. A new `[platform]` table chooses the adapter (`kind = "github"`,
  `host = "github.com"`): `gitlab` and `forgejo` are refused at load with "the … adapter is
  not implemented yet" rather than half-honoured, and a host other than github.com reaches
  `gh` as `GH_HOST` for GitHub Enterprise Server. The noun vocabulary is proposed in
  vibey-gh's ADR 0001 and awaits the operator's ratification
* **deploy:** the Helm chart (0.2.0) can run an in-cluster Ollama for the sovereign path. `ollama.enabled` (default `false`) adds a weights PVC, a ClusterIP Service on 11434, a single-replica `ollama/ollama:0.34.2` Deployment pinned by index digest and run as uid 10001 with its own security context, an optional `nvidia.com/gpu` limit (`ollama.gpu`), and a Job that `ollama pull`s `ollama.model` (default `qwen2.5-coder:14b`) and is named after a hash of its own pod template, so it re-pulls only when the model, image or endpoint changes. The worker gets `VIBEY_OLLAMA_URL`/`VIBEY_OLLAMA_MODEL`, `QWENLOOP_BASE_URL`/`QWENLOOP_MODEL` (with `/v1`) and, unless `ollama.qwenloopFeature=false`, `VIBEY_FEATURE_QWENLOOP=1`, all fully qualified like the DSN; `OLLAMA_CONTEXT_LENGTH` defaults to 32768 because qwenloop runs a 32K context. `worker.extraEnv` is new too. Defaults render byte-for-byte as before apart from the chart label, and a new `chart` CI job lints and diffs five profiles against goldens in `deploy/helm/golden/` (#121)
* **deploy:** the container image carries `codex`, the CLI codexloop drives, as upstream's static musl build 0.154.0: fetched in the build stage for `dpkg --print-architecture`, checked against a pinned per-architecture sha256 (plus its `LICENSE` and `NOTICE`), and copied into the runtime stage alone — no Node, no npm. The `image` job now asserts `codex --version` prints the pinned version and that `node`, `npm` and `npx` are absent (#121)
* **domain:** phase timing, the measured history a time-and-cost estimator needs (#88). A
  pure projection, `PhaseTimingProjection` in `domain/phase_timing.py`, reads one project's
  ledger and reports every phase visit: the `PhaseTransitioned` that entered it and the one
  that left it, ordered by `seq`, the wall-clock time between them, and what the visit spent
  by the budget brake's own rule, now published in the domain as `LedgerSpendRule`. Visits
  roll up per `(cycle, phase)`, because a phase can be visited twice in one cycle. The
  projection predicts nothing, and it never passes a guess off as a measurement. An open
  visit has no duration. A visit whose recorded clocks run backwards is clamped to zero and
  flagged `clock_skewed`. A visit whose entry the range never saw is flagged too. Only a
  visit that is none of these counts as `measured`. Spend that no visit can own is reported
  as `unattributed` instead of being dropped. There is no turn count: engine translation
  writes more than one `TurnCompleted` per real turn, so the projection reports
  `turn_completed_events` with a caveat beside it
* **gh:** the fit calculus reads a model the runner holds but has not loaded (via
  `/api/tags` and `/api/show`) instead of calling it the floor, reads the runner that
  `--base-url` or `VIBEY_OLLAMA_URL` names instead of always 127.0.0.1, and journals to
  `~/.local/state/vibey-gh/fit.jsonl` by default (`VIBEY_GH_FIT_JOURNAL`, `--journal`,
  `--no-journal`). Both local-model calls now size their context window through one
  `ContextSizer`, with unchanged windows. These are prerequisites for wiring the fit loop
  into live Ollama calls; swap actuation stays refused by design (#135)
* **build:** a capacity rejection during `build.verify`'s diff review now defers the job as capacity instead of being discarded. `run_and_record` reported `capacity_rejected`, but the verify handler never read it and judged the run on its verdict alone — so a reviewer out of capacity either failed as `WORK` (burning an unrefunded attempt, up to the `attempts_exhausted` park, while `RotationRecordingHandler` left the exhausted engine's circuit closed and kept handing it the same job) or, with a completing verdict in the same run, approved the item outright — the non-negotiable "a capacity rejection always outranks a completion claim" broken both ways. It now returns `Defer(capacity=True)` after `capacity_backoff` (a constructor keyword defaulting to 5 minutes, exactly as on `build.implement`), before any repair finding is resolved or any independence waiver is written, and `BuildVerifyHandler` takes a required `clock` ([#215](https://github.com/the-vibey-project/vibey/issues/215))
* **build:** gate commands now run isolated and bounded. `SubprocessGateRunner` — which runs `build.verify`'s gates and `git diff`, `build.integrate`'s gates and REVIEW's automated checks — handed every command vibey's whole environment minus `GIT_*`, let it inherit the worker's stdin, and waited on `communicate()` with no timeout, so one hung gate held its job's lease for as long as it hung while the heartbeat kept renewing it. Each command now leads a process group of its own and gets `gates.timeout_seconds` (default 1800); one that overruns is killed with its whole group and fails as exit 124, a failing gate for the repair loop rather than an error. A cancelled run (Ctrl-C, event-loop shutdown) kills and reaps its gate before the cancellation propagates, and the reap itself is bounded by `gates.kill_grace_seconds` (default 5), because asyncio's `wait()` never returns while a descendant that escaped the group still holds the pipes. stdin is `/dev/null`, and output that is not UTF-8 is decoded with replacement characters instead of raising. vibey's own Python environment (`VIRTUAL_ENV`, `PYTHONPATH`, `PYTHONHOME`, its venv's `bin` on `PATH`) is stripped with the same `isolate_python_env` engine sessions use, and the running interpreter's prefix counts as a venv only when it is one, so a system-Python install keeps `/usr/bin`. **Behaviour change:** a gate that found a tool only because it was installed beside vibey — the `ruff`, `bandit` or `pytest` of a development checkout's venv, REVIEW's default `ruff check .` included — no longer finds it and fails with exit 127. Install the tool where the project can reach it, or set `gates.isolate_python_env` to `false` in the project's config record. The worker builds one runner from the project's `gates` object, and a malformed one raises when the worker is built ([#212](https://github.com/the-vibey-project/vibey/issues/212))
* **infra:** every subprocess vibey kills is now killed with its whole process group and reaped within a bound, by one implementation, `infrastructure/process/reaper.py`'s `ProcessReaper`, which #212's gate runner, the loop-process adapter and the skills-context compiler all use (ADR-0017). The adapter's preflight probes (`<engine> --version`, `<engine> doctor`) and the `vibey-skills` CLI used to kill only the direct child and then wait on it with no bound. On CPython 3.12 that wait does not return while a descendant that escaped into a session of its own still holds the pipes, so a probe or a skills compile with such a descendant hung preflight or the BUILD job for as long as the descendant lived. Measured on 3.12.13: a 0.2 s timeout returned after 5.5 s and 6.0 s, when the escaped `sleep 6` exited. Both now start their child in a session of its own. On a timeout or a cancellation, `SIGKILL` goes to the whole group (ESRCH and macOS's EPERM for a zombie-only group are tolerated), and the reap gives up after a grace, logging `engine_process_not_reaped` (with the engine) or `skills_context_process_not_reaped`. The grace is `skills_context.kill_grace_seconds` (default 5, also declared in the `VibeyProject` CRD's `skillsContext`) and `LoopProcessAdapter.kill_grace_seconds` (default 5; the adapter is built without project config). The engine spawn also stripped `/usr/bin` and `/usr/local/bin` from every engine session on a system Python, because it always treated `sys.prefix` as a venv. It now asks the same `OrchestratorPythonEnv` the gate runner does, which counts the interpreter's prefix only when `sys.prefix != sys.base_prefix`. Gate behaviour, `gates.kill_grace_seconds` and `gate_process_not_reaped` are unchanged ([#283](https://github.com/the-vibey-project/vibey/issues/283))
* **engines:** local engines are preferred first (sub-doctrine 8.a). A new engine,
  `claudeloop-local` — the claudeloop binary on a local backend profile
  (`--profile NAME --preset …`, never `--effort`; cost 0/0; honest ceiling STANDARD) —
  joins `qwenloop` in a LOCAL tier behind `VIBEY_FEATURE_CLAUDELOOP_LOCAL` /
  `[features] claudeloop_local`, configured by `[engines.claudeloop_local]` (`profile`
  default `local`, overridable by `VIBEY_CLAUDELOOP_LOCAL_PROFILE`; `context_window`;
  `structured_verdict`, off until conformance proves it). BUILD selection runs SWRR within
  the LOCAL tier and falls back to paid engines only when no local engine is eligible,
  replacing qwenloop's standby filter; verify still rotates away from the implementer. With
  a local engine on and no `--provider`, `vibey work` and `vibey worker` run DESIGN and
  DECOMPOSE on the sovereign providers. Selection is confined to the worker's own pool,
  so a local engine's health row left over from before its switch was turned off can
  never be preferred over the engines the worker can actually run. `VIBEY_OLLAMA_URL` is the one local endpoint
  setting: qwenloop's process now gets `QWENLOOP_BASE_URL=<url>/v1` and `QWENLOOP_MODEL`
  from it through a new `LoopProcessAdapter.env_overlay`. One resolver,
  `LocalEngineSettings`, answers "which local engines are on" for bootstrap, `worker`,
  `work` and `doctor`. New guide: [Local models on Ollama](docs/guides/local-models-ollama.md)
  ([ADR-0038](docs/architecture/decisions/0038-local-engines-are-preferred-first.md);
  #236, #115)
* **engines:** a run that exits 78 (claudeloop's `BackendMisconfigured`: an unreachable
  local server, a model not pulled or failing to load, a context too small) parks its
  `build.implement` or `build.verify` job on an `engine_misconfigured` gate naming the
  engine's `doctor` command, instead of burning its retry ladder on a configuration
  fault (#236)
* **helm:** the `VibeyProject` CRD's `engines` enum accepts `qwenloop` and
  `claudeloop-local`
* **qwenloop:** qwenloop can now attach to an OpenAI-compatible server that is already running, with Ollama as the main target, instead of spawning llama-server or vllm, so the BUILD lane can run for free on an operator's existing Ollama. Before this change, `qwenloop doctor` exited 1 whenever llama-server and vllm were both missing, and vibey reads that exit as an auth failure, so qwenloop could never be selected on a machine that had only Ollama. Set `QWENLOOP_BASE_URL=http://127.0.0.1:11434/v1` (or pass `--base-url`, or set `base_url` in qwenloop's new TOML config file) and `auto` selects the new `openai-compat` backend. The model name is set explicitly (`QWENLOOP_MODEL`, `--model`, or `model`; the default is `qwen2.5-coder:14b`), and an optional API key is read only from `QWENLOOP_API_KEY`. `doctor` exits 0 only when the endpoint answers and serves the model, and says which check failed otherwise. `run`, `run --storm`, `server start`, and `server status` all use the same backend. qwenloop never starts or stops an attached server, and prints its API key as `<redacted>`. One more fix: vLLM is now launched with `--served-model-name`, so the model name each request sends is one vLLM actually serves ([qwenloop ADR 0003](src/vibey_runners/qwen/docs/architecture/decisions/0003-attach-openai-compatible-endpoint.md))
* **design:** sovereign DECOMPOSE — `vibey worker --provider qwenloop` now plans BUILD on
  the local model (`QwenloopWorkPlanProducer`) instead of the scripted test fake, whose
  items carried no verification commands. The plan is decoded under a JSON schema whose
  criterion ids are an enum of the spec's own, every item must carry a verification
  command and a checked criterion, dependencies must precede their dependents, and a plan
  that breaks any rule is refused whole rather than partly enqueued. Decoders are shared
  with the claudeloop producer (`design_json.WorkPlanDecoder`) (#115)
* **design:** one configurable Ollama client for both sovereign providers —
  `VIBEY_OLLAMA_URL` (default `http://127.0.0.1:11434`, `http`/`https` only),
  `VIBEY_OLLAMA_MODEL` (default `qwen2.5-coder:14b`, overridden by `--ollama-model` on
  `vibey work` and `vibey worker`) and `VIBEY_OLLAMA_TIMEOUT` (default 900 s) replace
  values that were hard-coded in the DESIGN provider (#115)
* **noloss:** the no-loss property suite runs the 10,000 adversarial examples the definition
  of done asks for, and they are adversarial. It ran Hypothesis' default 100 over a space of
  256 ledgers (four counts from 0..3, sequential ids, every kind contiguous), so a larger
  `max_examples` alone would have stopped at the space's edge; its adversarial check was four
  `parametrize` cases; and its expected brief came from the same `open_items` the gate uses,
  so it graded the gate with the gate's own answer key. The ledgers now have arbitrary ids
  from one shared pool, every kind interleaved, answers, resolutions and supersedes, several
  verdicts, and a presentation order unrelated to seq; the expectation comes from an
  independent reference model (`tests/domain/test_noloss_reference.py`); and the adversarial
  property drops a random subset of what the brief owes and requires every dropped item named
  under its own rule, and nothing else. A `noloss` Hypothesis profile (10,000 examples, no
  deadline) and marker drive the new required CI check `No-loss property suite (10,000
  examples)` on both branches, which prints Hypothesis' statistics on every run
  ([#213](https://github.com/the-vibey-project/vibey/issues/213))
* **governance:** the protected tests are protected by something. The no-loss suite, the
  chaos test, the full-cycle system test and `tests/live/` were guarded only by a refusal in
  the dormant `scripts/fleet/land.sh`, which targets repositories that no longer exist. A
  root `.github/CODEOWNERS` now owns them (and itself), both rulesets set
  `require_code_owner_review = true`, and `[merge_train] protected_paths` makes the merge
  train refuse such a pull request as "needs a human merge" before its `--admin` fallback
  could bypass that review; `tests/meta/test_protected_paths_agree.py` keeps the two lists
  identical. The ruleset keys take effect on the operator's next `vibey-gh reconcile`
  ([#213](https://github.com/the-vibey-project/vibey/issues/213))
* **gh:** the exact-head review's `--json-schema` is rendered from
  `ReviewContract.json_schema()` instead of hand-written in `pr-automation.yml`, so the
  schema the paid reviewer answers and the diff-groundable / wider-context split the local
  lane uses are one table. The rendered schema is byte-identical to the literal it replaces;
  this is groundwork for putting the sovereign lane first on the half it can carry (#133,
  slice 1 of 3)
* **gh:** the sovereign review lane now goes FIRST on the half of the review it can carry
  (sub-doctrine 8.a, #133). With a fresh heartbeat, `review-sovereign` (formerly
  `review-fallback`) reviews the exact-head diff on the operator's own runner before the
  paid review; for a trusted same-repository author its verdict carries `pass`, `summary`
  and `findings`, and the paid reviewer is handed only the sixteen documentation-contract
  judgments plus its own `wider_summary` / `wider_findings`. `vibey-gh pr-automation
  combine` composes the one verdict the gate reads, recording which lane carried each field,
  and replaces the `jq` that listed the sixteen judgments by name; the gate names the lane
  behind each half. A local finding never triggers automated repair. With no heartbeat the
  workflow behaves exactly as before, and with no API credit exactly as the local fallback
  did — both pinned by a golden capture of the previous gate. `local-review` gains
  `--role sovereign|fallback` (#133, slice 2 of 3)
* **claudeloop:** backend profiles — run claudeloop for free against Ollama, or any server
  that speaks the Anthropic Messages API, with `--profile NAME` / `CLAUDELOOP_PROFILE` and a
  `[profiles.NAME]` table carrying `base_url` and three model tiers. Claude Code still runs
  the agent loop; only the model behind it moves. A local profile blanks
  `ANTHROPIC_API_KEY` so a paid key never leaves the machine, refuses `claude-*` model ids
  and web search / deep research (neither exists there), records every turn at $0 — Claude
  Code prices a model it does not recognise at its default model's rate, a live run showed
  $0.0008365 for one free `qwen2.5-coder:1.5b` turn, and that guess used to reach
  `--max-budget-usd`, the 80% budget downgrade and the supervisor's brake — while keeping
  token counts, and applies the same environment to the capacity probe, which otherwise
  still asked Anthropic. Run meta records the backend, and `resume` refuses a session last
  run on another one. A backend that cannot serve the run — unreachable, model not pulled,
  model failed to load, context window too small for Claude Code's prompt — is a new
  terminal `BackendMisconfigured` capacity state that exits
  78 instead of being read as `Available` and re-sent turn after turn; a full local queue
  (HTTP 503) waits as `WindowExhausted(rate_limit_type="local")`. `claudeloop doctor
  --profile NAME` checks the token, that the endpoint answers, that every model the
  profile names is present, and that each tier makes real tool calls — the live smoke run
  found `qwen2.5-coder:14b` on Ollama writing its tool calls as text, typing the done
  marker, and "completing" a task it never did, so a local profile also turns off the
  done-marker fallback (`done_marker_fallback = false`): only a structured verdict ends a
  local run ([local backend guide](src/vibey_runners/claude/docs/guides/local-backend.md), #236)
* **gh:** `vibey-gh estimate --operation STAGE [--from STAGE] [--json]`, the first slice of
  the feasibility engine (#134). It judges the paper's six-materials state vector at every
  stage a run must pass. That vector has eighteen coordinates, each a value on 0..1 where
  1 is peak, or `unknown`, and each carries its source and measurement time. Feasibility
  is three-valued: a measured shortfall anywhere on the path is `no`, and an unmeasured
  coordinate can never produce `yes`. Agency shortfalls are listed first. The nine
  default stages, install through main-validation, and their requirement vectors are
  data that the new `[estimate]` section can replace. The fit calculus measures hardware
  and software availability, and the other sixteen coordinates are reported as `unknown`,
  which lowers the reported confidence. The local model's service time is projected from
  the fit journal. The stages' duration, the cost and the repair gradient are reported as
  `unknown`, each with its reason. The command is offline by default and exits 0, 1 or 3
  for yes, no or unknown. It is a capability on all five surfaces
* **gh:** one graded estimator, `vibey_gh.estimation` (#88, #134). The fit calculus's
  least squares now lives there, behind `GradedEstimatorInterface`: observations go in,
  and a prediction comes out with its basis and `n`, which can then be graded against
  the actual result. `fit.estimate_from` wraps it, and 400 randomized cases confirm its
  constants are identical to before. `vibey_gh` now ships `py.typed`, so `src/vibey` can
  import it under `mypy --strict`. That makes it ready for the vibey-side forecast, which
  is the follow-up that will combine it with `PhaseTiming`
* **ledger:** `vibey ledger export PROJECT --out FILE` publishes a project's ledger as a
  shard the repository commits, and `vibey ledger site --from FILE --out DIR --json-only`
  builds its static JSON surface with no database: `records/<event_id>.json`, an
  `index.json` for client-side search (id, seq, kind, phase, actor, time, digest, tokens)
  and a `manifest.json` (seq range, `digest_range`, the ledger's chain head, `holds`,
  `tier`, and every withheld count). What is published is a read-time projection through
  a default-deny policy (`domain/publication_policy.py`): allowlisted kinds and fields
  only, engine chatter and `untrusted` events withheld whole, absolute paths and email
  addresses stripped, `repo_path` never published, credential redaction last — and every
  event, field, path, address and credential withheld is counted, never silently dropped.
  Site output is deterministic and HTML-inert. See
  [What gets published](docs/guides/ledger-publication.md). Slices S3 and S4 of
  sub-doctrine 7.a, the searchable ledger (#137)
* **ledger:** `vibey ledger search` finds ledger records by record id (`--id`), payload digest
  (`--digest`, which names a payload, so it can match several records), actor (`--actor`: an
  engine id, a provenance, or `vibey` for events vibey wrote itself), time window
  (`--since`/`--until`, half-open, ISO-8601), any of several kinds (repeatable `--kind`), and
  literal case-insensitive text in the payload (`--text`), scoped to one project. Every
  criterion and the `--limit` run in SQL as one parameterised statement — nothing typed reaches
  the SQL text — and the result says when older matches were cut; `--json` prints every field
  of every event. Migration 0012 adds the digest, production-time and per-engine indexes the
  search reads. The first slice of sub-doctrine 7.a, the searchable ledger (#137)
* **ledger:** the ledger has a hash chain, derived from the rows rather than stored beside them
  (`domain/ledger_chain.py`). Each event's link is the SHA-256 of the previous link and every
  stored field of the event, from a per-project genesis; `verify` walks a whole ledger or a
  window from a trusted link, recomputes each payload's digest, and reports every gap,
  duplicate, foreign event, digest mismatch and disagreeing anchor rather than the first one.
  A window verifies alone from the link before it, which is what the storage tiers' chunk
  hashes will fold over (#114, #137)

#### Code Refactoring

* **gh:** one transport for every `gh` call vibey-gh makes, beginning with the shared
  marker-comment state. `vibey_gh.gh_transport.GhTransport`, declared by
  `vibey_gh/interfaces/gh_transport_interface.py`, gives the three answers the package's
  seven private `gh` runners already give — raise, report success as a boolean, or return
  a problem string — each byte-identical to the runner it replaces. `github_state` now
  rides on it, and with it every forge call that conversation, PR and issue automation,
  reconcile, rulesets and flatten make through `github_state`; before/after tests driving
  the old code and the new through the same fake `gh` on PATH show the same argv, working
  directory and outcome, so GitHub sees no difference. The first slice of the platform
  abstraction (#138), which the forge snapshot (#136) and capture (#145) build on

## [0.2.0] (2026-08-24)

Release commit [2d08a834](https://github.com/the-vibey-project/vibey/commit/2d08a834a28ae0312f31039ac2e12ffea9cb5fc6); published to PyPI 2026-08-28 once #92 and #93 (shipped in 0.3.0) unblocked the publish job.

### Features

* skills-context retrieval: `vibey new --skills-context-mode {off,shadow,inject}` and `--skills-context-budget`, backed by `infrastructure/skills_context.py` (`VibeySkillsContextCompiler`) and wired into the BUILD implement handler. These are CLI-flag-driven, recorded into the project's own config at creation time — there is no static `[skills_context]` `vibey.toml` table (`domain/config.py`'s `VibeyConfig` has no `skills_context` field) ([#82](https://github.com/the-vibey-project/vibey/issues/82)) ([7837d6f1](https://github.com/the-vibey-project/vibey/commit/7837d6f1764ed0f4591b53ff88fafa93f4fa2ff3))
* add opt-in qwenloop fallback engine ([#83](https://github.com/the-vibey-project/vibey/issues/83)) ([eb57670b](https://github.com/the-vibey-project/vibey/commit/eb57670be949b08795edd29196d2ddc0e6102270))
* `vibey recover` command ([#80](https://github.com/the-vibey-project/vibey/issues/80)) ([2438f3b9](https://github.com/the-vibey-project/vibey/commit/2438f3b9a85c66061a9c4fbc7b350be7f85fa724))
* vibey runs on Kubernetes — image, chart, KEDA autoscaling, and graceful scale-in ([#73](https://github.com/the-vibey-project/vibey/issues/73)) ([1918e94a](https://github.com/the-vibey-project/vibey/commit/1918e94a2cb80b23d348b4a35b7554905485a9c6))
* vibey doctor --cluster, plus four new fitness dimensions in runbook 18 ([#74](https://github.com/the-vibey-project/vibey/issues/74)) ([a4731cd6](https://github.com/the-vibey-project/vibey/commit/a4731cd6ffcd726a8800ae9ad931bf859220ba85))
* **operator:** kopf operator and the VibeyProject CRD ([#76](https://github.com/the-vibey-project/vibey/issues/76)) ([e1820c77](https://github.com/the-vibey-project/vibey/commit/e1820c77b9f4ccfb5a00badefbc23dc373c7e7d0))

### Bug Fixes

* **engines:** render valid CodexLoop plans ([f2f30bfa](https://github.com/the-vibey-project/vibey/commit/f2f30bfaca96c5350ab32901e8eaef250afe3f1e))
* **engines:** reap preflight subprocesses ([3dcebeb8](https://github.com/the-vibey-project/vibey/commit/3dcebeb89cc3f612066a19cb6ccdcce38d93962c))
* **budget:** record DESIGN spend so the brake can actually see it ([#78](https://github.com/the-vibey-project/vibey/issues/78)) ([971bf842](https://github.com/the-vibey-project/vibey/commit/971bf84294f6b68414b97ac9f7c6120869cff810))
* read codexloop's flat events, and accept terminal meta status as completion ([#72](https://github.com/the-vibey-project/vibey/issues/72)) ([4b5de059](https://github.com/the-vibey-project/vibey/commit/4b5de059f4c5a43917b6a66cc331252385624448))
* cursorloop takes the plan as --plan, and the flags check stops validating values ([#69](https://github.com/the-vibey-project/vibey/issues/69)) ([119cae99](https://github.com/the-vibey-project/vibey/commit/119cae9917192586c314131793b1a250fff8051e))
* worktree lifecycle reasserts core.bare=false on every mutating path ([#68](https://github.com/the-vibey-project/vibey/issues/68)) ([b530cffb](https://github.com/the-vibey-project/vibey/commit/b530cffbab594022ee9d5720995389ca9b6cfa80))
* **ci:** build TestPyPI under vibey-dev, the name that project holds ([#79](https://github.com/the-vibey-project/vibey/issues/79)) ([45259a24](https://github.com/the-vibey-project/vibey/commit/45259a24ffc439b0d2786eb4f2cb533d4819b7d3))

### Documentation

* runbooks 19-21 and four more fitness dimensions ([#75](https://github.com/the-vibey-project/vibey/issues/75)) ([88e87c86](https://github.com/the-vibey-project/vibey/commit/88e87c8675c54deb8d3825096efb17c0fe8b3ea2))
* runbook 15 — agent-surface sync across every installed IDE and bot ([#67](https://github.com/the-vibey-project/vibey/issues/67)) ([45da3519](https://github.com/the-vibey-project/vibey/commit/45da3519ed23261f3baa7bf2a415509f52d3817c))
* record Front 1 validation and accept the 135s suite deviation ([#71](https://github.com/the-vibey-project/vibey/issues/71)) ([0aaf422d](https://github.com/the-vibey-project/vibey/commit/0aaf422d094e90f27e8673f1914593816470999f))

### Miscellaneous Chores

* adopt vibey-gh guardrails and retire release-please ([#77](https://github.com/the-vibey-project/vibey/issues/77)) ([bd0b8c2b](https://github.com/the-vibey-project/vibey/commit/bd0b8c2b643e398d0a2344078f83eb19fdb26dbb))
* **tests:** template-database, xdist parallelism, unified coverage, hook diet ([#70](https://github.com/the-vibey-project/vibey/issues/70)) ([7067b2a3](https://github.com/the-vibey-project/vibey/commit/7067b2a35cd4e9ff202159ecb1077e6245ea2ca6))

## [0.1.2](https://github.com/the-vibey-project/vibey/compare/vibey-v0.1.1...vibey-v0.1.2) (2026-08-20)


### Documentation

* engagement refresh -- README, community files, license, templates ([#65](https://github.com/the-vibey-project/vibey/issues/65)) ([48ce5ac](https://github.com/the-vibey-project/vibey/commit/48ce5ac706c9b26cc036ab24d63ecd83828fdae6))


### Miscellaneous Chores

* cut 0.1.2 -- ship the engagement refresh to PyPI ([541e820](https://github.com/the-vibey-project/vibey/commit/541e820fe2d68ac3496cec2f4f7eac34f784bcc3))

## [0.1.1](https://github.com/the-vibey-project/vibey/compare/vibey-v0.1.0...vibey-v0.1.1) (2026-08-20)


### Features

* budget brake and escalation grants -- the last dead-end parks ([#56](https://github.com/the-vibey-project/vibey/issues/56)) ([138483c](https://github.com/the-vibey-project/vibey/commit/138483c430e60c7190ab9c1d132ad50352f9fe17))
* **e1:** live engine adapters, rotation wiring, full worker, two-mode harness ([#17](https://github.com/the-vibey-project/vibey/issues/17)) ([3d05a8a](https://github.com/the-vibey-project/vibey/commit/3d05a8ae2204fb0d50ca97010002f6edb3934862))
* make per-job engine rotation live in the worker (Phase 4) ([#41](https://github.com/the-vibey-project/vibey/issues/41)) ([074d279](https://github.com/the-vibey-project/vibey/commit/074d279621081f2b4b5d8545c68ce6b385dc5b0d))
* paid live worker test, and the two real-engine bugs it caught ([#44](https://github.com/the-vibey-project/vibey/issues/44)) ([c3885f7](https://github.com/the-vibey-project/vibey/commit/c3885f7173b8d82bd3399715f808e05f5cc700fb))
* prevent parallel-item merge conflicts and stale-finding loop-backs ([#49](https://github.com/the-vibey-project/vibey/issues/49)) ([812fdd7](https://github.com/the-vibey-project/vibey/commit/812fdd7930d1ad1e82e92c649a3123d22b8ff598))
* real Azure deploy path via the az CLI, behind an explicit flag ([#57](https://github.com/the-vibey-project/vibey/issues/57)) ([a254f23](https://github.com/the-vibey-project/vibey/commit/a254f23dca57f4f5d8fa8ef30e132d169aa98986))
* serialize concurrent integrates with a Postgres advisory lock (Phase 6) ([#43](https://github.com/the-vibey-project/vibey/issues/43)) ([f9e519b](https://github.com/the-vibey-project/vibey/commit/f9e519bfe87661174472e7cce1271d0519581a22))
* turn deterministic verify failures into a bounded repair loop ([#48](https://github.com/the-vibey-project/vibey/issues/48)) ([f793e8b](https://github.com/the-vibey-project/vibey/commit/f793e8bb46ae9c1f43f42109d5f303ff95cec857))
* verification discipline in prompts, and a race-proof conformance verdict check ([#54](https://github.com/the-vibey-project/vibey/issues/54)) ([b98bf81](https://github.com/the-vibey-project/vibey/commit/b98bf815cd737c44c36de4a1a94fd4a7b0014ccf))
* wire wind-down handoff into the worker (Phase 5) ([#42](https://github.com/the-vibey-project/vibey/issues/42)) ([021f6d2](https://github.com/the-vibey-project/vibey/commit/021f6d28c37f5a93b8b978c9f518b78a4caeef4f))
* worker phase 0 -- rotation-blocking bug fix, phase-aware ledger, queue primitives ([#37](https://github.com/the-vibey-project/vibey/issues/37)) ([028cc6f](https://github.com/the-vibey-project/vibey/commit/028cc6f4e45e7ce681e8c9a0be9a3bb5b9109fb0))
* worker phase 1 -- vibey worker dispatches for real through every phase handler ([#38](https://github.com/the-vibey-project/vibey/issues/38)) ([92e4c1c](https://github.com/the-vibey-project/vibey/commit/92e4c1c5a7258592b6b0c28aa0c1d9600a208dfc))
* worker phase 2 -- close the job chain end to end, DONE(local) reachable ([#39](https://github.com/the-vibey-project/vibey/issues/39)) ([20eb081](https://github.com/the-vibey-project/vibey/commit/20eb08139742deddda43ddbdf2fbc4becce06c41))
* worker phase 3 -- deployment spec/consent persistence, DONE(deployed) reachable ([#40](https://github.com/the-vibey-project/vibey/issues/40)) ([f89a46d](https://github.com/the-vibey-project/vibey/commit/f89a46d42360c67161431c1e05771367579f26cf))
* zero-touch answer contracts for interview and exhausted-repair gates ([#53](https://github.com/the-vibey-project/vibey/issues/53)) ([4d40202](https://github.com/the-vibey-project/vibey/commit/4d40202c15d3b43c315f1f440bb0ad974c853785))


### Bug Fixes

* a completed repair session resolves its finding, breaking the repair livelock ([#59](https://github.com/the-vibey-project/vibey/issues/59)) ([c4ef91d](https://github.com/the-vibey-project/vibey/commit/c4ef91dac043ff539958ea3027d95272e4d77b01))
* a gate command that cannot start is a failing gate, not a vibey failure ([#61](https://github.com/the-vibey-project/vibey/issues/61)) ([b708c7d](https://github.com/the-vibey-project/vibey/commit/b708c7d34de727a0015ea21a3634f6d922b96ccd))
* a positive rotation weight must never round down to zero ([#51](https://github.com/the-vibey-project/vibey/issues/51)) ([7e3d463](https://github.com/the-vibey-project/vibey/commit/7e3d463fcc3e07ca7dac5de7fa693ba75511b38f))
* bound the integrate repair loop and give repairs actionable merge instructions ([#52](https://github.com/the-vibey-project/vibey/issues/52)) ([6b186cc](https://github.com/the-vibey-project/vibey/commit/6b186cc08acff70937617764bc25ad9b94b1cab4))
* budget brake now reads the real spend engines write on TurnCompleted ([#58](https://github.com/the-vibey-project/vibey/issues/58)) ([d3248e4](https://github.com/the-vibey-project/vibey/commit/d3248e44e0c2225e226e3a6130abc61b8e548912))
* four autonomy blockers from the live demo's observability class ([#46](https://github.com/the-vibey-project/vibey/issues/46)) ([39c6388](https://github.com/the-vibey-project/vibey/commit/39c6388c642bcb5315146efb1d4dfa5e0c0e2688))
* implement help_text so the flags conformance check can run at all, fix two broken descriptors it found ([#33](https://github.com/the-vibey-project/vibey/issues/33)) ([c923345](https://github.com/the-vibey-project/vibey/commit/c923345d0d805a62b00b7378cfdd25797765d063))
* isolate engine sessions from the orchestrator's Python environment ([#47](https://github.com/the-vibey-project/vibey/issues/47)) ([dc254ee](https://github.com/the-vibey-project/vibey/commit/dc254ee0a77f309a3a5a394a24a7170435b0ad6b))
* map claudeloop's real event_type strings, same fabrication as agyloop's ([#32](https://github.com/the-vibey-project/vibey/issues/32)) ([89ff3fc](https://github.com/the-vibey-project/vibey/commit/89ff3fc132285b9636109f52c1093e01f1e878a6))
* normalize model-produced work item ids to the worktree shape ([#45](https://github.com/the-vibey-project/vibey/issues/45)) ([f688918](https://github.com/the-vibey-project/vibey/commit/f6889185cae4d9d8ce259054f4af5ed14397bdaf))
* only capacity Defers open circuits, and open circuits actually probe ([#50](https://github.com/the-vibey-project/vibey/issues/50)) ([717c797](https://github.com/the-vibey-project/vibey/commit/717c7971bd6569384c434ebfb405567fc8a26f82))
* reassert core.bare=false after land.sh removes the last worktree ([#31](https://github.com/the-vibey-project/vibey/issues/31)) ([f6ae923](https://github.com/the-vibey-project/vibey/commit/f6ae9231a6b7d09f81fa14a544b333f483c6e6db))
* replace codexloop/cursorloop's fabricated LOOP_EVENT_MAP entries with source-verified vocabulary ([#34](https://github.com/the-vibey-project/vibey/issues/34)) ([1bac413](https://github.com/the-vibey-project/vibey/commit/1bac413dfb67529ae4ff9be69a0b590594031b13))
* replace vague conformance prompt with trivially-completable task ([#23](https://github.com/the-vibey-project/vibey/issues/23)) ([b21cd57](https://github.com/the-vibey-project/vibey/commit/b21cd57777ba0bf78da28aefdbd19807b062121d))
* root LoopProcessAdapter run_dir under the run's own worktree, not adapter base_dir ([#21](https://github.com/the-vibey-project/vibey/issues/21)) ([48fd270](https://github.com/the-vibey-project/vibey/commit/48fd27023fff6eb82046ccff4acba38cbdd5841f))
* stop overriding claudeloop's --permission-mode to acceptEdits ([#12](https://github.com/the-vibey-project/vibey/issues/12)) ([b383ae9](https://github.com/the-vibey-project/vibey/commit/b383ae9f0f9de9c4d65070b71ecccd43e31efd9a))
* two production-blocking bugs found by a real subprocess conformance test ([#36](https://github.com/the-vibey-project/vibey/issues/36)) ([9088919](https://github.com/the-vibey-project/vibey/commit/9088919bd2b2970d40ae5aa7a9f738a4fb7cd1f9))


### Documentation

* fifteen expansion runbooks -- the platform buildout, dogfooded through vibey itself ([#60](https://github.com/the-vibey-project/vibey/issues/60)) ([8bc4484](https://github.com/the-vibey-project/vibey/commit/8bc44843e835f74ba9aefcf3344678bba42558a7))
* **provision:** refer to the marketplace by its new name, vibey-skills ([#26](https://github.com/the-vibey-project/vibey/issues/26)) ([3abeeb4](https://github.com/the-vibey-project/vibey/commit/3abeeb4b822a54c585104fa34b8860e491536afb))
* queue agyloop SDK harness handshake investigation (c3) ([#24](https://github.com/the-vibey-project/vibey/issues/24)) ([373bdfe](https://github.com/the-vibey-project/vibey/commit/373bdfe97e2008f124c7494cb7c6af26a63009e3))
* queue dogfooded investigation of the real-engine conformance timeout ([#22](https://github.com/the-vibey-project/vibey/issues/22)) ([1479cc6](https://github.com/the-vibey-project/vibey/commit/1479cc65f23bea7bcc16e0c99a58f66bfe8c6846))
* queue investigation of LoopProcessAdapter still failing against a healthy agyloop ([#25](https://github.com/the-vibey-project/vibey/issues/25)) ([538d9ee](https://github.com/the-vibey-project/vibey/commit/538d9ee596e3b5d481b382b9ab31070c6c0c24b7))
* queue loop_events.py agyloop event-type mapping fix ([#28](https://github.com/the-vibey-project/vibey/issues/28)) ([e6c90f2](https://github.com/the-vibey-project/vibey/commit/e6c90f20ef07de93ed15cfa099bde26484520226))
* rename e1-loop-event-map plan to match run.sh's REPO-suffix convention ([#29](https://github.com/the-vibey-project/vibey/issues/29)) ([c4df145](https://github.com/the-vibey-project/vibey/commit/c4df14583894e44b5cc380c182f398ab107a5ea0))
* strengthen E1 plan against premature Done declarations ([#13](https://github.com/the-vibey-project/vibey/issues/13)) ([95b1e8c](https://github.com/the-vibey-project/vibey/commit/95b1e8c4464005cbc0e03e4fb1fd8d47b87384d8))
* teach the runbook the zero-touch contracts ([#55](https://github.com/the-vibey-project/vibey/issues/55)) ([9df8690](https://github.com/the-vibey-project/vibey/commit/9df8690e793eb15548b28e0bfa67bf4ef3292ac7))
* update loop_events.py verification status now that both sinks are wired ([#35](https://github.com/the-vibey-project/vibey/issues/35)) ([301b3f5](https://github.com/the-vibey-project/vibey/commit/301b3f53d059561240eb3cb5a8fd0b909220fbd0))

## [0.1.0](https://github.com/the-vibey-project/vibey/releases/tag/vibey-v0.1.0) (2026-08-16)


### Features

* add structured logging, a -v ladder, and operator-facing errors ([53ca473](https://github.com/the-vibey-project/vibey/commit/53ca473c29c7d00cb196e6d6abba5c701cf55ff2))
* **azure:** implement AzureClientPort and mutation-guarded adapter (task 10.4) ([34f43c4](https://github.com/the-vibey-project/vibey/commit/34f43c470b491ee844b24ac34e0a152b009cc77d))
* **build:** agent-surface provisioning into BUILD worktrees (task 6.3) ([c3fd680](https://github.com/the-vibey-project/vibey/commit/c3fd680cfe3be1714c589f43f50be43fd88018c7))
* **build:** budget check before effort escalation (task 6.7) ([8d71791](https://github.com/the-vibey-project/vibey/commit/8d71791d49d825b8d876e523bfa1832f4ca13371))
* **build:** build.implement -- engine run, tail, and ledger (task 6.4) ([fa37161](https://github.com/the-vibey-project/vibey/commit/fa371612c29a280a6bb62e8d9a8a7aa7bf8b5355))
* **build:** build.integrate -- merge, gate, isolate-not-rollback (task 6.8) ([c5f9759](https://github.com/the-vibey-project/vibey/commit/c5f97592c27921cc27869bb22631805220c3616a))
* **build:** build.verify -- gates, criterion coverage, diff review (task 6.5) ([a18a123](https://github.com/the-vibey-project/vibey/commit/a18a12311f4414a98c6e18becc6f874e52089ee8))
* **build:** BUILD→REVIEW and BUILD→DESIGN phase guards (task 6.10) ([27c13d1](https://github.com/the-vibey-project/vibey/commit/27c13d171f2619672a8e82c6685599491402e2e2))
* **build:** forced rotation constraint on effort tier crossings (task 6.6) ([be47648](https://github.com/the-vibey-project/vibey/commit/be47648307d5c0a8b4f54ca84976c3813ee49caa))
* **build:** parallelism limiter -- min(config, eligible×2, cpu) (task 6.9) ([b49d0df](https://github.com/the-vibey-project/vibey/commit/b49d0df35d3840ac8b09bd6c10e4e9b4487eff60))
* **build:** real git worktree manager for BUILD work items (task 6.2) ([e363772](https://github.com/the-vibey-project/vibey/commit/e3637723335272fc037170202bd36886d37b9fbc))
* **build:** start M6 -- build.decompose and BUILD-entry wiring (task 6.1) ([b7fa97f](https://github.com/the-vibey-project/vibey/commit/b7fa97f1afa4103d45195377c5482acafe99128e))
* **cli:** implement operational cli commands (task 8.2) ([6e30e8f](https://github.com/the-vibey-project/vibey/commit/6e30e8f807fc0e496d5a40874674b5a76b692fe6))
* **deploy:** add CLI/TUI surfaces for deployment commands (task 10.12) ([c3ec5b4](https://github.com/the-vibey-project/vibey/commit/c3ec5b40db40a57e8a0747aa23e27f07cbb12697))
* **deploy:** add full offline delivery-to-deployment system test (task 10.13) ([4d8f3f5](https://github.com/the-vibey-project/vibey/commit/4d8f3f532a71598cb5a4b3d2631666b40d8e12c8))
* **deploy:** implement deployment retry and escalation ladder (task 10.7) ([3a36710](https://github.com/the-vibey-project/vibey/commit/3a3671069f083bc5d90703ca7833808138f2fed5))
* **deploy:** implement Phase 4 deploy design interview and acceptance (task 10.3) ([ec3a924](https://github.com/the-vibey-project/vibey/commit/ec3a9247021fcbbfb8e88da772460a5174fe14fe))
* **deploy:** implement Phase 5 deploy execution graph handler (task 10.6) ([b6adba0](https://github.com/the-vibey-project/vibey/commit/b6adba0efe0c0055e726fbde53d0563d978bce80))
* **deploy:** implement Phase 6 review demo and failure triage handlers (task 10.10) ([5dc516a](https://github.com/the-vibey-project/vibey/commit/5dc516a6f648458dd4b8556b0754edcfc2162cef))
* **deploy:** implement Phase 6 review loop routing handler (task 10.11) ([3053219](https://github.com/the-vibey-project/vibey/commit/305321919f5559a22d9b7537e430995af2310109))
* **deploy:** implement progressive exposure and recovery evaluation (task 10.8) ([a9d4f71](https://github.com/the-vibey-project/vibey/commit/a9d4f710c8f418af1412ced4f79f8de880dde63b))
* **deploy:** implement runtime verification contract evaluation (task 10.9) ([c4f90eb](https://github.com/the-vibey-project/vibey/commit/c4f90eba393f017e936d302d5161e8d48546ae85))
* **deployment:** implement DeploymentSpec, consent verification, and failure routing (task 10.2) ([032e441](https://github.com/the-vibey-project/vibey/commit/032e44129e098080a8f9414f95606789fc4794ea))
* **design:** wire the DESIGN -&gt; VISUAL_DESIGN/BUILD choice gate into accept ([b1459d1](https://github.com/the-vibey-project/vibey/commit/b1459d11942ee6d8a9ae62af17839aa96ffaf7cd))
* **domain:** add media-provider capability discovery and rotation (5.9/5.10) ([8293d22](https://github.com/the-vibey-project/vibey/commit/8293d22baa179a0c55f4c9c7f575647b72f065c5))
* **domain:** add VISUAL_DESIGN phase and its opt-in guard (M5 task 5.6) ([8f4c1a9](https://github.com/the-vibey-project/vibey/commit/8f4c1a9605da7cbbac3b4b42ff062cbbee2f222c))
* **domain:** add VisualInventory, the screen/state matrix for M5 task 5.7 ([751803f](https://github.com/the-vibey-project/vibey/commit/751803f065278301c4956e3a797c728525573c11))
* **iac:** implement IaC static checks, preflight, and what-if evaluation (task 10.5) ([75fef62](https://github.com/the-vibey-project/vibey/commit/75fef62e00872860e9f3f2debecc38acf975b054))
* implement M1 pure domain (phase machine, rotation, no-loss gate) ([7114e37](https://github.com/the-vibey-project/vibey/commit/7114e37f21b9ee4e0aaa96c66deadc8f9ae9f369))
* implement M2 durable queue and crash-safe workers ([6cbff9b](https://github.com/the-vibey-project/vibey/commit/6cbff9b2f2ef751b25d04ce9f8a92a50bd520693))
* implement M3 engine adapters and conformance suite ([0b6c1cc](https://github.com/the-vibey-project/vibey/commit/0b6c1cc08700fb8bbb70aeb7630bff4991ef9c39))
* implement M4 ledger and handoff -- the no-loss critical path ([df9243f](https://github.com/the-vibey-project/vibey/commit/df9243f17a47847fec2c7c1b9973a5ae95395ac3))
* **notify:** implement desktop notifications and webhook publisher (task 8.4) ([7d2988c](https://github.com/the-vibey-project/vibey/commit/7d2988cb7a1f5f63ab9118bff95c897ac0256ab7))
* **observability:** implement opentelemetry and metrics exports (task 8.3) ([45de50a](https://github.com/the-vibey-project/vibey/commit/45de50abb751084bbcdf21f451ea2d34761ef61b))
* **phase:** expand pure phase machine to deployment stage set (task 10.1) ([cfe7357](https://github.com/the-vibey-project/vibey/commit/cfe7357a9247e68ad4e82c4085b620cbaf843496))
* **review:** implement automated findings pre-triaging (task 7.3) ([8a264ea](https://github.com/the-vibey-project/vibey/commit/8a264ea3c6572651aa2ec2ae10dc2c02032df06a))
* **review:** implement deployment opt-in handoff to deploy design (task 7.8) ([31ff71f](https://github.com/the-vibey-project/vibey/commit/31ff71fc0df982eb5935f8b7f339eb95dfa3a949))
* **review:** implement deployment-choice gate (task 7.7) ([ac9e697](https://github.com/the-vibey-project/vibey/commit/ac9e6977e1c380b040a23ec8b4828d414f20cd9d))
* **review:** implement re-entrant design scoped to findings (task 7.6) ([c916d8c](https://github.com/the-vibey-project/vibey/commit/c916d8cec0d6a2aff4599b79fb5b862a50967128))
* **review:** implement review.collect and ledger-grounded QA (task 7.2) ([b750b81](https://github.com/the-vibey-project/vibey/commit/b750b816fe123035895eaf9d64b8de24121e04be))
* **review:** implement review.demo and deltas projection (task 7.1) ([b88488e](https://github.com/the-vibey-project/vibey/commit/b88488ed8e93c4843fb407a66ddc95e760d05090))
* **review:** implement review.triage classification (task 7.4) ([ecff22f](https://github.com/the-vibey-project/vibey/commit/ecff22fe724dacdbce27db1f7f618062230e481a))
* **review:** wire loopback routing and cycle increment (task 7.5) ([ff2dea9](https://github.com/the-vibey-project/vibey/commit/ff2dea91dbfc3fa53b1666a1240f604d52a95217))
* scaffold M0 repo skeleton, onion contract, CI, and vibey.toml schema ([578421f](https://github.com/the-vibey-project/vibey/commit/578421fa079bb1aa7f6c4889ab53c7a9651639df))
* **security:** implement destructive-command prevention guard (task 9.2) ([dcb8d30](https://github.com/the-vibey-project/vibey/commit/dcb8d30858f02e10faf577e1978aed1068051494))
* **security:** implement hardened container isolation runtime (task 9.1) ([f59f630](https://github.com/the-vibey-project/vibey/commit/f59f630295f61eff4c3b523534bd222d35942308))
* **security:** implement scope-bound mutation guard (task 9.3) ([0fb9eb8](https://github.com/the-vibey-project/vibey/commit/0fb9eb87481ee67405abefe02aeed000d6034fb2))
* **security:** implement untrusted prompt defense and delimiter shielding (task 9.4) ([c7544e4](https://github.com/the-vibey-project/vibey/commit/c7544e44100394596f25c575688c608ce6d76d6c))
* **tui:** implement live dashboard TUI (task 8.1) ([8bec60f](https://github.com/the-vibey-project/vibey/commit/8bec60ff8e39c40f79cf51d314376bdffe52ee8b))
* **tui:** implement replay mode for watch command (task 8.5) ([cdb34dc](https://github.com/the-vibey-project/vibey/commit/cdb34dc01ae3b0cde5ddd7b3ef84f0950fb5c50e))
* **visual:** close the loop -- VISUAL_DESIGN -&gt; BUILD accept/waive (task 5.13) ([508bb71](https://github.com/the-vibey-project/vibey/commit/508bb717830e32c894b981379dbd44678bc5a30a))
* **visual:** wire visual.inventory/visual.plan job handlers and persistence ([6a5231c](https://github.com/the-vibey-project/vibey/commit/6a5231c2d3d33a310aaba6150c160dd94d9d19c8))


### Bug Fixes

* align rotation weights with ADR-0005 ([3f63fcd](https://github.com/the-vibey-project/vibey/commit/3f63fcd9d1c853dcdff16e9796e0c1e2f1e14d46))
* **cli:** repair unreachable `vibey design accept` and cover build_app() paths ([3987618](https://github.com/the-vibey-project/vibey/commit/39876189a11667e915adde0a4e404b4d0604045f))
* **cli:** stabilize CliRunner terminal styling across all CLI test files ([#1](https://github.com/the-vibey-project/vibey/issues/1)) ([ac76131](https://github.com/the-vibey-project/vibey/commit/ac7613169d1308a49dc3325a9460a4f42ad4ba7f))


### Documentation

* add session handoff for continuing after M4 ([78d77b8](https://github.com/the-vibey-project/vibey/commit/78d77b8b804a7653e6a6129bb10d30e80d0533f3))
* add the agyloop invocation, and stop hardcoding one done marker ([068940c](https://github.com/the-vibey-project/vibey/commit/068940ce46bafbb266f6051a0e0b1155b005a73a))
* add the fleet program runbook ([5768382](https://github.com/the-vibey-project/vibey/commit/57683820fc61d13f695ffd4dfc91356dc3c03068))
* make visual and deployment stages opt in ([329dd2b](https://github.com/the-vibey-project/vibey/commit/329dd2bf82140660a367694d47b8cf77bbcf56e7))
* plan six-phase Azure deployment lifecycle ([30047f7](https://github.com/the-vibey-project/vibey/commit/30047f754705e9b7d3dddac03a22c629e59ebf43))
* **security:** document threat model and security policy (task 9.5) ([a254fc1](https://github.com/the-vibey-project/vibey/commit/a254fc1885285ad9cd7b98d5ff9f81ce1963ef3d))
* update README status for M7 completion and format system test ([0cf7bd3](https://github.com/the-vibey-project/vibey/commit/0cf7bd3596e366929dc34e98d543e75329bcbe3c))


### Miscellaneous Chores

* cut the first vibey release ([ee841fa](https://github.com/the-vibey-project/vibey/commit/ee841fa65b92e9911c8bdeb595577ebb1321d82e))
