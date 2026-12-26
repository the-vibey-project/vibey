# qwenloop

This package is an autonomous, local-model session runner, installed as two
commands — two engines that are the same runner under different names
(vibey ADR-0064):

| Engine | Default model on an endpoint | Settings it reads | Config file | In vibey |
|---|---|---|---|---|
| `gptossloop` | `gpt-oss:20b` (GPT-OSS 20B) | `GPTOSSLOOP_*` | `<user config dir>/gptossloop/config.toml` | the sovereign default engine, on unless switched off |
| `qwenloop` | `qwen3:14b` (Qwen3 14B) | `QWENLOOP_*` | `<user config dir>/qwenloop/config.toml` | opt-in (`VIBEY_FEATURE_QWENLOOP=1`) |

Each reads only its own settings, so naming a model for one never changes the
other's. Everything else is shared: the verbs (`run`, `stop`, `wind-down`,
`prompt`, `doctor`, …), the run records in `.qwenloop/runs/<run-id>/`, the
`QWENLOOP_TASK_FULLY_COMPLETE` marker, the `qwenloop-verdict` fence, and the
pinned llama.cpp/vLLM profiles. `qwenloop` asks for `qwen3:14b` rather than
Qwen2.5-Coder because the runner drives native tool calls, and
`qwen2.5-coder:14b` on Ollama writes its calls out as text; before ADR-0064 the
bare `qwenloop` asked for `gpt-oss:20b`, which is now `gptossloop`'s job.

The runner attaches to a server that is already running, such as Ollama (see
[Attach to Ollama](#attach-to-ollama-or-any-openai-compatible-endpoint)), or
starts its own: a portable llama.cpp/Q5_K_M profile, or BF16 through vLLM on
Linux NVIDIA systems with at least 40 GiB of usable VRAM, both pinned to
Qwen2.5-Coder 14B. The examples below use `qwenloop`; every one works the same
with `gptossloop` and its own settings.

Model installation is always explicit. The package, tests, `doctor`, and Vibey
integration never download model weights.

## Install

`qwenloop` ships inside the `vibey-engine` package (vibey ADR-0037); there is no
separate `qwenloop` project to install:

```bash
uv tool install vibey-engine    # or: pipx install vibey-engine / pip install vibey-engine
```

The Python package never bundles model weights.

## Quick start

```bash
qwenloop model install --profile portable
qwenloop model verify
qwenloop doctor
qwenloop run plan.md --run-id <uuid> --cwd <worktree>
```

The stable run contract is `.qwenloop/runs/<run-id>/`, exit code `75` for a
graceful wind-down, the `QWENLOOP_TASK_FULLY_COMPLETE` marker, and a
`qwenloop-verdict` result fence.

## Inference profiles

| Profile | Backend | Intended hardware | Model installation |
|---|---|---|---|
| `portable` | llama.cpp Q5_K_M | Apple Silicon, Linux CPU, supported offload GPUs | Explicit `qwenloop model install --profile portable` |
| `nvidia-bf16` | vLLM BF16 | Linux NVIDIA with at least 40 GiB free VRAM | Operator-managed pinned Hugging Face/vLLM cache |

Servers bind to loopback and require a per-launch bearer token. Qwenloop never
silently changes backend during a run.

## Attach to Ollama, or any OpenAI-compatible endpoint

The `openai-compat` backend attaches to an inference server that someone else runs
instead of spawning llama-server or vllm. Ollama is the main target, but any server that
answers `GET /models` and `POST /chat/completions` under its base URL works:
LM Studio, a vLLM someone else runs, or a hosted gateway.

```bash
ollama pull qwen3:14b
export QWENLOOP_BASE_URL=http://127.0.0.1:11434/v1   # the OpenAI base URL, /v1 included
qwenloop doctor                                      # 0 only if it answers AND serves the model
qwenloop run plan.md --run-id <uuid> --cwd <worktree>

ollama pull gpt-oss:20b
export GPTOSSLOOP_BASE_URL=http://127.0.0.1:11434/v1
gptossloop doctor
gptossloop run plan.md --run-id <uuid> --cwd <worktree>
```

A running run takes follow-ups: `qwenloop prompt <run-id> "<text>" --cwd <worktree>`
writes one into the run's control inbox, and the model reads it at the start of its next
turn, once, in the order follow-ups were sent. Each is recorded as a `prompt.received`
event and moved to `control/ack` when it is taken.

qwenloop never owns an attached server. `start` checks that the endpoint answers and
serves the configured model, and fails with a message naming which check failed. `stop`
does nothing. `auto` selects `openai-compat` whenever a base URL is configured, and an
explicit `--backend` still wins. `--backend openai-compat` with no base URL attaches to
Ollama's default address, `http://127.0.0.1:11434/v1`. `run`, `run --storm`,
`server start`, and `server status` all use the same backend. A run records the
endpoint URL in place of a pinned revision and digest, because the endpoint manages the
model, not qwenloop.

Each engine reads its own environment variables: `GPTOSSLOOP_*` for `gptossloop`,
`QWENLOOP_*` for `qwenloop` (written `<PREFIX>_*` below).

| Setting | Flag | Environment | Config key | Default |
|---|---|---|---|---|
| Endpoint base URL | `--base-url` | `<PREFIX>_BASE_URL` | `base_url` | unset |
| Model name sent to the endpoint | `--model` | `<PREFIX>_MODEL` | `model` | `gpt-oss:20b` (gptossloop), `qwen3:14b` (qwenloop) |
| Endpoint API key | — | `<PREFIX>_API_KEY` | — | none, so no `Authorization` header is sent |
| Endpoint probe timeout (seconds) | — | — | `endpoint_timeout_seconds` | `5` |
| Shell tool command timeout (seconds) | — | `<PREFIX>_SHELL_TIMEOUT_SECONDS` | `shell_timeout_seconds` | `120` |
| Storm guard: shortest file (lines at HEAD) judged gutted | — | — | `storm_gutted_min_lines` | `40` |
| Storm guard: net lost fraction of a file that means gutted | — | — | `storm_gutted_loss_fraction` | `0.5` |
| Backend | `--backend` | — | `backend` | `auto` |
| Turn limit | `--max-turns` | — | `max_turns` | `40` |
| Consecutive empty replies retried before a run fails | — | — | `max_empty_reply_retries` | `2` |
| Tool-call protocol: `auto` carries calls as text for a model whose Ollama reports no tool-calling, `native` and `text` force either | — | — | `tool_protocol` | `auto` |
| Characters of each tool-call argument value recorded in `events.jsonl` | — | — | `max_recorded_argument_chars` | `200` |
| Characters of an empty reply's reasoning recorded as an excerpt | — | — | `empty_reply_reasoning_excerpt_chars` | `400` |
| Characters of one tool result shown to the model (the rest is cut, and the cut named) | — | — | `max_tool_result_chars` | `12000` |
| Server startup wait (seconds) | — | — | `startup_timeout_seconds` | `180` |
| Context window (tokens) | — | — | `context_window` | `32768` |

A flag beats an environment variable, which beats the config file, which beats the
default. The config file is TOML, read from `$<PREFIX>_CONFIG`. When that is unset,
it is read from `<user config dir>/<engine>/config.toml` — for qwenloop
`~/Library/Application Support/qwenloop/config.toml` on macOS and
`~/.config/qwenloop/config.toml` on Linux, and the same under `gptossloop/` for
gptossloop. A missing default file is fine. A missing
file named by `<PREFIX>_CONFIG`, invalid TOML, an unknown key, or a base URL that is
not `http(s)://` stops the command with exit code 2 and a message naming the problem.
The API key is read only from the environment: it never goes in a file or on a command
line. `portable_profile`, `nvidia_profile`, and `idle_timeout_seconds` are checked for
validity, but nothing uses them yet.

A run's model can call `read_file`, `write_file`, `edit_file`, `shell`, `search` (file
contents, literal unless `regex` is true), `find` (file names, by glob or substring) and
`open_file` (`read_file` by the name gpt-oss reaches for, with an optional line range), and
`outline` (a source file's declarations with line numbers and no bodies; `exports_only` keeps just what
other files can import, so an engine learns what exists without reading the file).
Every path stays inside the run's worktree. An unknown tool name is answered with the list
of the ones that exist. How much one call may read or return is set in the config file's
`[tools]` table, and a limit the model asks for can only narrow these. A `search` that
could not read a candidate file (too large, binary, not UTF-8, unreadable) says so, and
marks its answer `complete: false`. A `regex` search runs in a child process that is killed
at `search_timeout_seconds`, because a pattern can backtrack catastrophically:

| `[tools]` key | Bounds | Default |
|---|---|---|
| `max_read_chars` | characters `read_file` / `open_file` return | `200000` |
| `max_search_matches` | matching lines `search` returns | `40` |
| `max_find_results` | paths `find` returns | `60` |
| `max_line_chars` | characters kept of one matching line | `160` |
| `max_file_bytes` | larger files are skipped by `search` | `2000000` |
| `max_skipped_examples` | skipped files `search` names (it always counts them all) | `5` |
| `search_timeout_seconds` | how long a `regex` search may run before it is killed | `10` |
| `skip_dirs` | directory names `search` and `find` never enter | `.git`, `.venv`, `node_modules`, caches, `.qwenloop` |

Ollama must be able to hold `context_window` tokens. Set its own context length
(`OLLAMA_CONTEXT_LENGTH`, or the model's `num_ctx`) to at least `context_window`, or
lower `context_window` to match. Otherwise Ollama quietly drops the start of a long
prompt, which qwenloop has already trimmed to `context_window`.

## Development

```bash
uv sync --extra dev
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src/qwenloop
uv run lint-imports
uv run pytest -q
uv run bandit -q -r src/qwenloop
```

First-party code is held to 100% line and branch coverage. Model and hardware
smokes are deliberately separate from the hermetic CI suite.

## Release workflow

Qwenloop uses `develop` as its integration branch and `main` as its release
branch. `vibey-gh` provides provenance fingerprints, merge-train automation,
derived versions, promotion, and post-release branch realignment.

## License

Qwenloop is MIT licensed. Qwen2.5-Coder model artifacts are separately licensed
under Apache License 2.0 and are downloaded only after an explicit operator
command. Models an endpoint serves — GPT-OSS 20B, Qwen3 14B — are the endpoint's,
under their own licenses, and this package never downloads them.
