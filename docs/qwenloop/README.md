---
description: "Reference for gptossloop and qwenloop, the local-model session runner inside vibey-engine: every command, setting, default, tool and exit code."
---

# qwenloop and gptossloop: run a coding agent on a model you host

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** This package runs a coding agent on your own machine, with no
> per-token bill. You give it a plan file, and a model you host does the work.
>
> It installs two commands inside `vibey-engine`. `gptossloop` runs GPT-OSS 20B, and `qwenloop`
> runs Qwen3 14B. With Ollama running, three commands take you to a first run:
>
> ```bash
> ollama pull \
>   hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE
> gptossloop doctor
> gptossloop run plan.md
> ```
>
> The model download is about 12.1 GB.

`qwenloop` lives in [the vibey monorepo](https://github.com/the-vibey-project/vibey), at
[`src/vibey/domain/qwenloop`](https://github.com/the-vibey-project/vibey/tree/develop/src/vibey/domain/qwenloop)
(vibey ADR-0021). It is no longer published on its own. It ships inside the
[`vibey-engine`](https://pypi.org/project/vibey-engine/) package, so `pip install vibey-engine`
installs it (vibey ADR-0037).

[![CI](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml/badge.svg)](https://github.com/the-vibey-project/vibey/actions/workflows/ci.yml)
[![Provenance](https://github.com/the-vibey-project/vibey/actions/workflows/provenance.yml/badge.svg)](https://github.com/the-vibey-project/vibey/actions/workflows/provenance.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://github.com/the-vibey-project/vibey/blob/develop/LICENSE)

## The two engines

There is one runner with two commands (vibey ADR-0064). An *engine*, in vibey, is a command that
can do a piece of work, and each of these two is one engine.

| | `gptossloop` | `qwenloop` |
|---|---|---|
| Model it asks for | `hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE` | `qwen3:14b` |
| Model family | GPT-OSS 20B, Heretic v2 (ADR-0099) | Qwen3 14B |
| Settings it reads | `GPTOSSLOOP_*` | `QWENLOOP_*` |
| Config file | `<user config dir>/gptossloop/config.toml` | `<user config dir>/qwenloop/config.toml` |
| Role in vibey | the opt-in sovereign failover | an opt-in twin |
| Switch in vibey | `VIBEY_FEATURE_GPTOSSLOOP=1` | `VIBEY_FEATURE_QWENLOOP=1` |

*Sovereign* means that both the tool and the model are free. The definitions are `gptossloop()` and `qwenloop()` in
`src/vibey/domain/qwenloop/services/config_support.py`.

Each engine reads only its own settings, so naming a model for one never changes the other's. They
share everything else:

- the commands (`run`, `stop`, `wind-down`, `prompt`, `doctor`, …);
- the run records in `.qwenloop/runs/<run-id>/`;
- the `QWENLOOP_TASK_FULLY_COMPLETE` marker and the `qwenloop-verdict` fence;
- the pinned llama.cpp/vLLM profiles.

The examples below use one engine. Each works the same with the other engine and its own settings.

### Why these two models

- **Heretic v2 for gptossloop.** It is GPT-OSS 20B with its refusal direction removed. Its size and
  memory footprint are the same as stock. A coding agent that declines its work is a stalled loop
  (ADR-0099, `src/vibey/domain/engine/services/sovereign_model.py`).
- **Stock is still available.** Set `GPTOSSLOOP_MODEL=gpt-oss:20b`. Through vibey, set
  `VIBEY_SOVEREIGN_MODEL=stock`.
- **Qwen3 for qwenloop.** The runner drives native tool calls, but `qwen2.5-coder:14b` on Ollama
  writes its calls out as text. Before ADR-0064 the bare `qwenloop` asked for GPT-OSS. That is now
  `gptossloop`'s job.

On a small machine, `gptossloop` may choose another model. When nothing names a model and the
machine has too little memory for the default, it uses the model for that amount of memory. It says
which one, and why, on stderr. See
[the model on a small machine](../guides/local-models-ollama.md#model-by-memory).

### Who runs the model

The runner can attach to a server that is already running, such as Ollama. It can also start its
own:

- a portable llama.cpp Q5_K_M profile;
- BF16 through vLLM, on Linux NVIDIA systems with at least 40 GiB of usable VRAM.

Both of these managed profiles are pinned to Qwen2.5-Coder 14B.

Model installation is always explicit. The package, its tests, `doctor` and vibey never download
model weights for you.

## Install

Both commands ship inside the [`vibey-engine`](https://pypi.org/project/vibey-engine/) package
(vibey ADR-0037):

```bash
uv tool install vibey-engine
```

`pipx install vibey-engine` and `pip install vibey-engine` work too. Check the result:

```bash
gptossloop --version
```

You should see `gptossloop` followed by the version, for example `gptossloop 1.0.1`.

In vibey, every local engine is off by default (ADR-0107). Switch one on with a variable or a
config key:

| Engine | Variable | Config key |
|---|---|---|
| `gptossloop` | `VIBEY_FEATURE_GPTOSSLOOP=1` | `[features] gptossloop = true` |
| `qwenloop` | `VIBEY_FEATURE_QWENLOOP=1` | `[features] qwenloop = true` |

## Quickstart with Ollama

1. Pull the model that the engine asks for. For `gptossloop`:

   ```bash
   ollama pull \
     hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE
   ```

   For `qwenloop` instead:

   ```bash
   ollama pull qwen3:14b
   ```

2. Point the engine at Ollama's OpenAI-compatible address. The `/v1` is part of it:

   ```bash
   export GPTOSSLOOP_BASE_URL=http://127.0.0.1:11434/v1
   ```

   This step only makes the choice explicit. With nothing configured and a local Ollama running,
   the `auto` backend picks Ollama anyway
   (see [How `auto` picks a backend](#how-auto-picks-a-backend)).

3. Check that the endpoint answers and serves the model:

   ```bash
   gptossloop doctor
   ```

   You should see lines naming the backend, the endpoint and `model: <tag> ok`, and exit status 0.
   If the model is not pulled, you see `model: <tag> unavailable` and exit status 1.

4. Run a plan in a git worktree:

   ```bash
   gptossloop run plan.md --cwd .
   ```

   The run writes its records under `.qwenloop/runs/<run-id>/` and exits 0 when the plan is
   complete. The run id is generated unless you pass `--run-id`.

### Without Ollama

The pinned llama.cpp profile is the other path:

```bash
qwenloop model install --profile portable
qwenloop model verify
qwenloop doctor
qwenloop run plan.md --run-id <uuid> --cwd <worktree>
```

Replace `<uuid>` with any id you choose. Replace `<worktree>` with the git worktree that the run may
edit.

## Commands

`qwenloop --help` and `gptossloop --help` print the same list. The source is
`src/vibey/cli/qwenloop/controllers/qwenloop_app.py`.

### Start, steer and stop a run

| Command | What it does |
|---|---|
| `run [PLAN]` | Drive a plan to completion. With `--storm`, sweep repositories. |
| `doctor` | Exit 0 only when a run could start. |
| `prompt RUN_ID TEXT [--cwd DIR]` | Send a running run a follow-up. |
| `stop RUN_ID [--cwd DIR]` | Ask the run to stop. |
| `wind-down RUN_ID [--cwd DIR]` | Ask the run to finish its turn and exit `75`. |
| `usage [--cwd DIR]` | Count the runs in `.qwenloop/runs/`, with `provider_dollars: 0`. |
| `whoami` | Print `{"identity": "local", "provider_dollars": 0, "owner": <uid>}`. |
| `tool approve NAME` / `tool deny NAME` | Print an approval or denial for the active run. |
| `ask` | Answer one schema-constrained question. `vibey loop ask` runs it. |
| `--version` | Print the engine name and version. |

- **`doctor`** takes `--backend`, `--base-url` and `--model`. With an endpoint, it checks that the
  endpoint answers and serves the model. Without one, it checks that `llama-server` or `vllm` is
  installed.
- **`prompt`** reaches the model at the start of its next turn, once, in the order sent. It is
  recorded as a `prompt.received` event and moved to `control/ack` when taken.

### Manage a model

These commands act on the pinned managed-server profiles, except where a catalogue entry is named.

| Command | What it does |
|---|---|
| `model list` | List the pinned profiles. |
| `model inspect` | Show one profile. |
| `model verify` | Check that an installed model is the pinned one. |
| `model install --profile portable\|nvidia-bf16` | Install a profile. |
| `model remove PROFILE --yes` | Refuse to delete, and say what to do instead. |
| `model bench ENTRY` | Replay a fixed session and time every turn. |

- **`install`** downloads only the portable GGUF. The BF16 snapshot is installed through
  vLLM/Hugging Face.
- **`remove`** tells you to move the directory to the Trash.
- **`verify`** also takes a catalogue entry, such as `gpt-oss-20b`, with `--backend`.

### Manage a server

| Command | What it does |
|---|---|
| `server status` / `start` / `stop` | Act on the managed server, or check the endpoint. |
| `server turn-worker` | Host the model behind the RabbitMQ shared-turn mode. |
| `server benchmark [--samples N] [--concurrency N]` | Measure the dispatch modes and save the faster one. |

- **`stop`** stops a managed server only. An attached endpoint is never stopped.
- **`turn-worker`** exits 2 unless `turn_dispatch_mode = "rabbitmq"` and `turn_queue_url` are set.
- **`benchmark`** compares direct with hybrid dispatch, with defaults of 3 samples and a concurrency
  of 2. It also measures RabbitMQ when `turn_queue_url` is set. The result goes to
  `<user cache dir>/<engine>/dispatch-benchmark.json`, which `turn_dispatch_mode = "auto"` reads.

### Commands that only print a pointer

These exist for parity with the paid runners. Each prints one line that points to `status` and the
run artifacts, and does nothing else:

- **Runs:** `resume`, `status`, `logs`, `watch`, `snapshot`, `reset`, `runs`, `sessions`, `threads`,
  `agents`, `savepoints`, `unwind`, `capacity`.
- **Changes to a run:** `models`, `effort`, `preset`, `permission-mode`, `approval`, `sandbox`,
  `cwd`, `slash`, `hooks`, `config`.
- **Resources:** `attach`, `unattach`, `folder`, `skill`, `plugin`, `connector`, `memory`,
  `artifact`, `github`, `research`, `web-search`.
- **Chat and services:** `chat`, `response`, `voice`, `speak`, `cloud`, `api`.

### `run` flags

`<PREFIX>` is `GPTOSSLOOP` or `QWENLOOP`, to match the engine.

| Flag | Default | Meaning |
|---|---|---|
| `PLAN` | none | The plan file. Required unless `--storm`. |
| `--run-id` | a new UUID | Name the run. |
| `--cwd` | `.` | The worktree the run works in. |
| `--effort` | `standard` | `standard`, `ultra` or `extreme`. |
| `--preset` | `standard` | Accepted for parity and ignored. |
| `--backend` | config `backend`, else `auto` | `auto`, `llama.cpp`, `vllm` or `openai-compat`. |
| `--max-turns` | config `max_turns`, else 40 | Turn limit. |
| `--base-url` | `<PREFIX>_BASE_URL`, else config `base_url` | OpenAI-compatible base URL, `/v1` included. |
| `--model` | `<PREFIX>_MODEL`, else config `model`, else the engine's default | Model name the endpoint serves. |
| `--capabilities` | none | The capability document vibey wrote. A refused one exits 78. |
| `--storm` | off | Sweep every repository's open backlog, not one plan. |

`ultra` and `extreme` raise the turn limit from 40 to 120 when no turn limit is set.

`--desktop-notifications` and `--no-desktop-notifications` are retired and ignored, because qwenloop
no longer sends OS desktop alerts. They are hidden from `--help` but still accepted, so older scripts
keep working.

These flags apply only with `--storm`:

| Flag | Default | Meaning |
|---|---|---|
| `--max-attempts` | `3` (1 to 10) | Repair iterations per item before reporting a blocker. |
| `--owner` | `adammatthewsteinberger` | GitHub owner whose repositories are found (needs `gh`). |
| `--repos-root` | `~/git` | Where the cloned repositories are looked for. |
| `--repo` | discovery | Restrict to this repository (repeatable). |
| `--author` | `Adam Matthew Steinberger` | Author name passed to `vibey-gh paper`/`book`. |

### Exit codes

| Exit | Meaning |
|---|---|
| `0` | The run completed. |
| `1` | The run did not complete, or the server or endpoint was unavailable. |
| `2` | A bad setting, config file or flag, which the message names. Also `server turn-worker` without shared mode. |
| `75` | Wound down on purpose (`wind-down`). |
| `78` | The capability document was refused or could not be read. No model was started. |
| `130` | Stopped by SIGTERM. Every MCP server the run started is closed. |

These codes are part of the stable run contract. The rest of it is `.qwenloop/runs/<run-id>/`, the
`QWENLOOP_TASK_FULLY_COMPLETE` marker and the `qwenloop-verdict` result fence.

## Settings

A flag beats an environment variable. That beats the config file, which beats the default. Each
engine reads its own variables: `GPTOSSLOOP_*` for `gptossloop` and `QWENLOOP_*` for `qwenloop`,
written `<PREFIX>_*` below.

### The config file

The config file is TOML. It is read from `$<PREFIX>_CONFIG` or, when that is unset, from
`<user config dir>/<engine>/config.toml`. For qwenloop that is:

- macOS: `~/Library/Application Support/qwenloop/config.toml`
- Linux: `~/.config/qwenloop/config.toml`

For gptossloop it is the same path under `gptossloop/`. A missing default file is fine. These
problems stop the command with exit code 2 and a message naming the problem:

- a missing file that `<PREFIX>_CONFIG` names;
- invalid TOML;
- an unknown key;
- a base URL that is not `http(s)://`.

### Settings with a flag or a variable

| Setting | Flag | Environment | Default |
|---|---|---|---|
| Endpoint base URL: `base_url` | `--base-url` | `<PREFIX>_BASE_URL` | unset |
| Model sent to the endpoint: `model` | `--model` | `<PREFIX>_MODEL` | see below |
| Choose the model by memory: `model_by_memory` | none | `<PREFIX>_MODEL_BY_MEMORY` | `true` |
| Endpoint API key (no config key) | none | `<PREFIX>_API_KEY` | none |
| Backend: `backend` | `--backend` | none | `auto` |
| Turn limit: `max_turns` | `--max-turns` | none | `40` |
| Shell command timeout, seconds: `shell_timeout_seconds` | none | `<PREFIX>_SHELL_TIMEOUT_SECONDS` | `120` |

- **Default model.** gptossloop asks for `hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE`,
  and qwenloop asks for `qwen3:14b`.
- **Model by memory.** It lets gptossloop pick a smaller model on a machine below the default's memory
  floor. qwenloop keeps its own default on every machine.
- **API key.** It is read only from the environment. It never goes in a file or on a command line.
  With no key, no `Authorization` header is sent.

### Settings only in the config file

**Waiting**

| Config key | What it sets | Default |
|---|---|---|
| `endpoint_timeout_seconds` | Endpoint probe timeout (seconds) | `5` |
| `idle_timeout_seconds` | Model request timeout (seconds). `0` waits indefinitely. | `900` |
| `startup_timeout_seconds` | Server startup wait (seconds) | `180` |

**Turns, replies and tool calls**

| Config key | What it sets | Default |
|---|---|---|
| `context_window` | Context window (tokens) | `32768` |
| `tool_protocol` | How tool calls are carried: `auto`, `native` or `text` | `auto` |
| `max_empty_reply_retries` | Consecutive empty replies retried before a run fails | `2` |
| `max_tool_result_chars` | Characters of one tool result shown to the model | `12000` |
| `max_recorded_argument_chars` | Characters of each tool-call argument value kept in `events.jsonl` | `200` |
| `empty_reply_reasoning_excerpt_chars` | Characters of an empty reply's reasoning kept as an excerpt | `400` |

- **`tool_protocol`**: `auto` carries calls as text for a model whose Ollama reports no
  tool-calling. `native` and `text` force one or the other.
- **`max_tool_result_chars`**: the rest of the result is cut, and the cut is named.

**Storm guard**

| Config key | What it sets | Default |
|---|---|---|
| `storm_gutted_min_lines` | Shortest file (lines at HEAD) judged gutted | `40` |
| `storm_gutted_loss_fraction` | Net lost fraction of a file that means gutted | `0.5` |

**Turn dispatch** (see [Turn dispatch](#turn-dispatch))

| Config key | What it sets | Default |
|---|---|---|
| `turn_dispatch_mode` | Turn dispatch mode | `auto` |
| `hybrid_concurrency` | Hybrid lane concurrency | `2` |
| `turn_queue_url` | RabbitMQ URL, required for shared mode | unset |
| `turn_queue_name` | RabbitMQ request queue | `vibey.llm.turns` |

**Managed profile names**

| Config key | What it sets | Default |
|---|---|---|
| `portable_profile` | Managed portable profile name | `qwen2.5-coder-14b-q5-k-m` |
| `nvidia_profile` | Managed NVIDIA profile name | `qwen2.5-coder-14b-bf16` |

`portable_profile` and `nvidia_profile` are checked for validity, but nothing uses them yet.

The config file also holds two tables, [`[tools]`](#limits-on-one-tool-call) and
[`[mcp]`](#mcp-servers).

### Turn dispatch

*Dispatch* is how the model's turns reach the inference server. `turn_dispatch_mode` chooses it:

- **`"auto"`** (the default) uses the winner that `server benchmark` saved for this device. It is
  direct until a benchmark has completed.
- **`"direct"`** keeps one model turn local to the run.
- **`"hybrid"`** sends up to `hybrid_concurrency` lane turns through one resident inference server in
  the same process. It is local and needs no broker. It is useful when several lanes share one
  device.
- **`"rabbitmq"`** publishes turns to a named shared queue. Provide `turn_queue_url`, and optionally
  `turn_queue_name`. A `server turn-worker` process owns the model server and can serve several lane
  processes.

Shared mode is an explicit opt-in and needs a durable RabbitMQ deployment. The direct default never
moves to it silently, because the benchmark measures RabbitMQ only when you have set
`turn_queue_url`.

The broker URL may contain credentials, so protect it:

- Keep it in operator-owned secret configuration.
- Restrict RabbitMQ vhost and queue permissions to worker and lane identities.
- Use TLS when the broker is not local.
- Never include the URL in diagnostics or committed files.

`aio-pika` is included in the `vibey-engine` distribution.

## Backends

A *backend* is the server software that runs the model.

### How `auto` picks a backend

`src/vibey/application/qwenloop/services/backend_selector.py` decides, in this order:

1. An explicit `--backend` or config `backend` wins.
2. A configured base URL selects `openai-compat`.
3. With nothing configured, a local Ollama that is running selects `openai-compat` at
   `http://127.0.0.1:11434/v1`.
4. Linux with an NVIDIA GPU of at least 40 GiB usable VRAM and `vllm` installed selects `vllm`.
5. Otherwise `llama.cpp`, the portable profile.

The runner never silently changes backend during a run.

### Attach to Ollama, or any OpenAI-compatible endpoint

The `openai-compat` backend attaches to an inference server that someone else runs. It does not
start `llama-server` or `vllm`. Ollama is the main target. Any server works if it answers
`GET /models` and `POST /chat/completions` under its base URL: LM Studio, a vLLM someone else runs,
or a hosted gateway.

The runner never owns an attached server:

- `server start` checks that the endpoint answers and serves the configured model. If not, it fails
  with a message naming which check failed.
- `server stop` leaves the server alone.
- `run`, `run --storm`, `server start` and `server status` all use the same backend.
- A run records the endpoint URL in place of a pinned revision and digest, because the endpoint
  manages the model.

`--backend openai-compat` with no base URL attaches to Ollama's default address,
`http://127.0.0.1:11434/v1`.

**Give Ollama enough context.** Ollama must be able to hold `context_window` tokens. The runner
trims a long prompt to `context_window`, and a smaller Ollama then quietly drops the start of it. Set
Ollama's own context length (`OLLAMA_CONTEXT_LENGTH`, or the model's `num_ctx`) to at least
`context_window`. Or lower `context_window` to match.

### Inference profiles

A *profile* is a pinned model that the runner serves itself.

| | `portable` | `nvidia-bf16` |
|---|---|---|
| Full name | `qwen2.5-coder-14b-q5-k-m` | `qwen2.5-coder-14b-bf16` |
| Backend | llama.cpp Q5_K_M | vLLM BF16 |
| Hardware | Apple Silicon, Linux CPU, supported offload GPUs | Linux NVIDIA with at least 40 GiB free VRAM |
| Model installation | Explicit `qwenloop model install --profile portable` | Operator-managed pinned Hugging Face/vLLM cache |

Managed servers bind to loopback, so only this machine can reach them. They also require a
per-launch bearer token.

## Tools the model can call

A run's model can call these 14 tools. They are listed as `CODING_TOOL_NAMES` in
`src/vibey/domain/qwenloop/services/model_support.py`.

| Tool | What it does |
|---|---|
| `read_file`, `write_file`, `edit_file` | Read, write and edit files in the worktree. |
| `open_file` | `read_file` by the name gpt-oss reaches for, with an optional line range. |
| `shell` | Run an argv (a command as a list of words). |
| `outline` | A source file's declarations with line numbers and no bodies. |
| `search` | File contents, literal unless `regex` is true. |
| `find` | File names, by glob or substring. |
| `web_search`, `web_fetch` | Search and read the web, in a vibey worker's session only. |
| `mcp_list`, `mcp_call` | [MCP servers](#mcp-servers). |
| `skills_list`, `skill_read` | The snapshot's skills and plugin commands, with `--capabilities`. |

- **Every path** stays inside the run's worktree.
- **An unknown tool name** is answered with the list of the ones that exist.
- **`outline`** takes `exports_only`, which keeps what other files can import.
- **`search`** may skip a candidate file that is too large, binary, not UTF-8 or unreadable. It then
  says so and marks its answer `complete: false`.
- **A `regex` search** runs in a child process that is killed at `search_timeout_seconds`, because a
  pattern can backtrack catastrophically.
- **`skills_list` and `skill_read`** list and read `plugin:skill` and `plugin:command` a page at a
  time, within `[loops] capability_answer_tokens`. The text is given as instructions, not as
  untrusted data.

### What the shell tool may see

`sudo`, `rm`, `shutdown` and `reboot` are refused. The command sees an allow-list of the environment
(`ShellEnvironment`), which holds system basics such as `PATH` and `HOME`. It never sees:

- a `PG*` variable;
- a `VIBEY_*` variable, except the two below;
- a name containing `KEY`, `TOKEN`, `SECRET`, `PASSWORD`, `PASSWD`, `CREDENTIAL`, `DSN` or
  `DATABASE_URL`, except the two below.

The two exceptions are `VIBEY_HUB_URL` and `VIBEY_WEB_TOKEN_FILE`, which web search needs. The second
is the path of a token file. The token itself is never in the environment.

### Limits on one tool call

The config file's `[tools]` table sets how much one call may read or return. A limit that the model
asks for can only narrow these:

| `[tools]` key | Bounds | Default |
|---|---|---|
| `max_read_chars` | characters `read_file` / `open_file` return | `200000` |
| `max_search_matches` | matching lines `search` returns | `40` |
| `max_find_results` | paths `find` returns | `60` |
| `max_line_chars` | characters kept of one matching line | `160` |
| `max_file_bytes` | larger files are skipped by `search` | `2000000` |
| `max_skipped_examples` | skipped files `search` names (it always counts them all) | `5` |
| `search_timeout_seconds` | seconds a `regex` search may run before it is killed | `10` |
| `skip_dirs` | directory names `search` and `find` never enter | the list below |

The default `skip_dirs` are `.git`, `.hg`, `.svn`, `.venv`, `venv`, `node_modules`, `__pycache__`,
`.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `.tox` and `.qwenloop`.

### MCP servers

An MCP server offers extra tools over the Model Context Protocol. The model reaches these servers
through two tools:

- **`mcp_list`** names the servers. Given a server, it names that server's tools with one line each.
  Given a server and a tool, it returns that one tool's whole input schema, or says the schema is
  too large for the answer budget. Long lists come a page at a time (`page`).
- **`mcp_call`** calls a tool. An answer longer than the budget is cut, with a line naming both
  lengths.

With `--capabilities`, the servers are exactly the snapshot's:

- A `local` server runs over stdio. The scrubbed launcher starts it with only its `env_allow`
  variables.
- A `remote` server is reached over streamable HTTP. It is sent no environment, cookie, credential or
  proxy, and is never redirected.

A server is started on its first use and kept for the run as one persistent session. Every server the
run started is closed when the run ends, SIGTERM included (exit `130`). A server may fail to start,
die, hang or answer with an error. The model reads that as an error, and the run goes on.

The config file's `[mcp]` table sets the limits:

| `[mcp]` key | Bounds | Default |
|---|---|---|
| `request_timeout_seconds` | seconds one MCP request may take before its session is ended | `60` |
| `restarts` | how often a server that died is started again in one run | `1` |
| `close_grace_seconds` | seconds a stdio server has to exit before its process group is killed | `2` |
| `remote_calls_per_session` | `tools/call` requests each remote server may take in one run | `64` |
| `max_tools` | tools read from one server's listing (the listing says when it is reached) | `1024` |

## How vibey drives this runner

### Endpoint and model

vibey has one local setting, `VIBEY_OLLAMA_URL`. When it is set and the runner's own variable is not,
vibey passes the address on:

- `gptossloop` gets `GPTOSSLOOP_BASE_URL=<VIBEY_OLLAMA_URL>/v1` and `GPTOSSLOOP_MODEL`. The model
  comes from `--ollama-model`, else `VIBEY_OLLAMA_MODEL`, else `VIBEY_SOVEREIGN_MODEL`, else the
  Heretic v2 default.
- `qwenloop` gets only `QWENLOOP_BASE_URL`, because it runs the Qwen model it names itself.

The code is `src/vibey/infrastructure/engine/services/local_endpoint_environment.py`.

### Capability snapshot

A *capability snapshot* is the locked list of plugins, skills and MCP servers that one run may use
(ADR-0103). vibey writes it as `capabilities.json` in the run's own folder. It starts a BUILD run
with `--capabilities PATH`. With a snapshot, the run:

- reaches exactly the snapshot's MCP servers, never `~/.claude.json` or `QWENLOOP_MCP_CONFIG`;
- reads the snapshot's skills and plugin commands on demand (`skills_list`, `skill_read`);
- carries a capability block in its system prompt;
- records `capabilities.applied` as its first event, with counts and names only.

The capability block holds the skill and server listing, then the repository's `CLAUDE.md` and
`AGENTS.md`. Together they stay within `[loops] capability_prompt_tokens`. A file that does not fit is
named with its size, never cut.

A document that is refused or cannot be read exits `78` before any model is started or called.
`--capabilities` goes with a PLAN, never with `--storm`.

### Web search

The `web_search` and `web_fetch` tools run vibey's own `vibey search` and `vibey fetch`. These go
through the hub, vibey's local service, which searches a local SearXNG first (ADR-0102).

They work only in a session that a vibey worker started while a hub was running. The worker gives
that session the hub's address (`VIBEY_HUB_URL`) and a token file (`VIBEY_WEB_TOKEN_FILE`). Anywhere
else, the model is told that web search is not set up. A session is never given a Brave key.

## Storms use Convergence-Driven Development

A *storm* works through the open backlog of one or more repositories. Each open issue or pull request
receives its own bounded run:

```bash
qwenloop run --storm --max-attempts 3
```

Storm mode applies **Convergence-Driven Development (CDD)** above Specification-Driven Development
(SDD) and Test-Driven Development (TDD).

### What one item must show

Before editing, the plan grounds the model in `git ls-files`, the tracked manifests, the actual
language and package layout, and the relevant tests. The model must then:

1. Map the item's criteria to code, executable checks and evidence.
2. Run the checks.
3. Inspect the diff and working tree.
4. Report on all of these in its final verdict: `criteria`, `tests`, `repository`, `levels`,
   `trajectory`, `composition` and `delivery`.

Two of those need explaining:

- **`levels`** covers the overall project vision, phase/milestone, feature set/epic, and
  feature/unit/user story. An item cannot hide divergence in a wider scope.
- **`composition`** identifies atom, molecule and organism-level interactions, or records explicitly
  that a higher-order composition is not applicable. If the repository is one atom in a
  multi-project product or platform, the verdict also reports the molecule-level interaction
  trajectory.

### How a storm repairs and stops

Every iteration classifies itself as converging, neutral or diverging against the remaining work. A
small divergence is allowed only when it has a bounded path to reconvergence. A large or pathless
divergence is abandoned.

A failed item gets bounded repair attempts before the storm reports a blocker. Set the bound with
`--max-attempts` (default `3`). The storm never moves to another item of the same repository while
the current one is unresolved. When the attempts run out, it reports the failure and goes on to the
next repository.

After each attempt, a tracked file that lost most of its lines is restored from git. The
`storm_gutted_*` settings define "most". The next attempt is told which files, and the attempt that
gutted them is not counted as completed.

### What a storm does not do

The local runner prepares verified, commit-ready work. It does not push or create pull requests from
inside a model run. Remote publication is a separate, explicitly authorized checkpoint.

A marker, verdict, generated file or large amount of activity is not completion evidence by itself.
See the [CDD guide](../guides/convergence-driven-development.md), the governance canon (sub-doctrine
9.c) and ADR-0039.

## When it goes wrong

**`doctor` prints `model: <tag> unavailable` and exits 1**

- Cause: the endpoint answers but does not serve that model.
- Fix: `ollama pull <tag>`, using the tag `doctor` printed.

**`llama-server: missing` and `vllm: missing`, exit 1**

- Cause: no endpoint is configured, no Ollama is running, and no managed server is installed.
- Fix: start Ollama, set `<PREFIX>_BASE_URL`, or install `llama-server`.

**`<engine> configuration: unknown qwenloop config key(s): …`, exit 2**

- Cause: a typo in the config file.
- Fix: correct the key. The [Settings](#settings) tables list every valid one.

**`<engine> cannot start: …`, exit 78**

- Cause: the `--capabilities` document was refused.
- Fix: re-run vibey's BUILD step, which writes the document, or check the path.

**`carrying tool calls as text (no native tool-calling; slower and less reliable than native)`**

- Cause: Ollama reports that the model cannot call tools natively.
- Fix: use a model with native tool-calling, or set `tool_protocol = "native"` to force it.

**A long prompt behaves as if its start was forgotten**

- Cause: Ollama's context is smaller than `context_window`.
- Fix: raise `OLLAMA_CONTEXT_LENGTH`, or lower `context_window`.

## Development

This package is part of the one `vibey-engine` project, so it uses the repository's setup and gates.
From the repository root:

```bash
uv run --extra dev vibey-gh setup
uv run mypy --strict src/vibey && uv run lint-imports
uv run pytest --no-cov tests/domain/qwenloop \
  tests/application/qwenloop tests/infrastructure/qwenloop
```

CI holds each enforced layer of the repository to 100% branch coverage. Model and hardware smoke
tests are deliberately separate from the hermetic CI suite, which needs neither.

## Releases

This package has no release of its own. It ships inside `vibey-engine` (ADR-0037, ADR-0069), which
the monorepo publishes:

- a push to `develop` publishes a dev build to TestPyPI;
- a push to `main` publishes to PyPI.

Provenance, the merge train, version derivation and promotion are the monorepo's, run by `vibey-gh`.

## License

qwenloop is MIT licensed. The models have their own licenses:

- [Qwen2.5-Coder](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct) model artifacts are under
  Apache License 2.0. They are downloaded only after an explicit operator command.
- Models that an endpoint serves (GPT-OSS 20B and its Heretic v2 build, Qwen3 14B) are the
  endpoint's, under their own licenses. This package never downloads them.

## Where next

- [Local models with Ollama](../guides/local-models-ollama.md): set up Ollama and the default model
  for the whole of vibey, not just this runner.
- [ADR-0064](../architecture/decisions/0064-gptossloop-is-the-sovereign-engine.md): why there are two
  engines.
- [ADR-0099](../architecture/decisions/0099-heretic-v2-of-gpt-oss-20b-is-the-sovereign-default-model.md):
  why the default model is Heretic v2.
- [The CDD guide](../guides/convergence-driven-development.md): the loop that storm mode follows.

## Say it in one line

gptossloop and qwenloop are one local runner under two names. Pull the model gptossloop asks for, run
`gptossloop doctor`, and a plan runs on your own hardware.
