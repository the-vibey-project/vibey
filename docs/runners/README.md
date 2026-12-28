---
description: "Reference for vibey-runners-common, the stdlib-only code shared by vibey, its runners and vibey-gh: the loop capability bundle, JSON-RPC, the MCP client and the run ports."
---

# vibey-runners-common: the code every loop shares

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** This package holds the code that more than one member of the
> family needs. It has no third-party dependency.
>
> It ships inside `vibey-engine`, so there is nothing to install or run on its own. Read this page when
> you change how a loop is given plugins, skills or MCP servers.

It holds five things:

- the loop capability bundle (ADR-0103), which decides what every loop is given;
- a JSON-RPC 2.0 peer;
- an MCP client;
- the shared run ports, which are the interfaces the runners have in common;
- the memory probe.

vibey, claudeloop, codexloop, the local runner (`gptossloop`/`qwenloop`) and vibey-gh all import it.

## Who uses it

| Importer | Files that import it |
|---|---|
| engine (the conductor and its hub) | 34 |
| codexloop | 15 |
| claudeloop | 12 |
| local runner (`qwenloop`, `gptossloop`) | 12 |
| vibey-gh | 3 |

The counts are the Python files under `src/vibey/` in each context that import from the shared code.
Each importer uses it for something different:

- **engine**
  - the capability bundle and the marketplace lock, mostly through their interfaces;
  - the JSON-RPC codec and error vocabulary behind `vibey mcp` and `vibey acp`;
  - the MCP protocol versions.
- **codexloop:** the shared run ports.
- **claudeloop:** the shared run ports, reading a run's capability document, instruction files, and the
  scrubbed MCP launch.
- **local runner:** the capability document, the skill shelf, and the MCP client.
- **vibey-gh:** the memory probe, for `vibey-gh fit`, among others.

### What belongs here, and what does not

Only the protocols and use cases that genuinely converge across the family live here. Each runner still
owns:

- its own domain layer;
- its own vendor-specific concrete implementations (in `infrastructure/`);
- any interface or use case whose shape differs too much between runners. A forced shared version would
  misrepresent one of them, so it stays local to the runner that needs it.

### What it may depend on

The shared code uses the standard library and `vibey` itself, and nothing third-party. That is why
vibey's pure `domain/` and `application/` layers may import parts of it (ADR-0017).

`import-linter` holds two contracts here:

- shared code depends on no concrete runner;
- interfaces declare seams but never consume them.

## `capabilities/`: the loop capability bundle

This is the largest part (`src/vibey/capabilities/runners/`), and it is the code of ADR-0103. The bundle
is what every loop is given: marketplaces, plugins, MCP servers and skills. The person declares it, its
content is locked, and it is fetched only on the person's word.

`vibey loops marketplace|plugin|mcp|skills|snapshots` is the command line over it.

### Declare the bundle

| Module | What it does |
|---|---|
| `services/bundle_spec.py` | Reads the `[loops]` table strictly into a bundle. |
| `models/defaults.py` | What a bundle holds when the person has said nothing. |
| `services/marketplace_manifest.py` | Reads a marketplace's `.claude-plugin/marketplace.json`. |
| `models/marketplace_catalog.py` | What one marketplace offers. |

- **The defaults** are the `vibey` marketplace that ships in the wheel and the `currency-research`
  plugin. `vibey` is a reserved name that a person-added marketplace may not take.
- **The manifest reader** never leaves the marketplace.
- **The catalog** also names every plugin it lists that cannot be used here, with the reason.

### Lock it and give it to a run

A *snapshot* is the locked bundle that one run is given.

| Module | What it does |
|---|---|
| `services/capability_lock.py` | The marketplace lock. |
| `services/sidecar_lock.py` | The exclusive file lock held while the marketplace lock is changed. |
| `services/capability_resolver.py` | Turns a bundle into a locked, run-scoped snapshot. |
| `models/capability_snapshot.py` | What one run is given. |
| `services/snapshot_copier.py` | Copies locked marketplace content into the run's own folder. |
| `services/snapshot_document.py`, `services/snapshot_document_store.py` | The `capabilities.json` document. |
| `services/git_folder_guard.py` | Decides which entry is a marketplace's own `.git`, by file identity. |

- **The marketplace lock** records what each tree hashed to when the person locked it.
- **`capabilities.json`** is written by the conductor into the run's folder. A runner reads it back with
  `--capabilities PATH`.

### Let the model read it

| Module | What it does |
|---|---|
| `services/skill_index.py` | Indexes a set of plugins' `skills/*/SKILL.md`. |
| `services/plugin_command_index.py` | Indexes their `commands/*.md`. |
| `services/skill_shelf.py` | A run's skill shelf: what a loop may read on demand. |
| `services/instruction_file_reader.py` | The repository's `CLAUDE.md` and `AGENTS.md` as instruction text. |
| `services/token_estimate.py` | The one token estimate that the limits are measured in. |

- **The skill shelf** is `skills_list` and `skill_read` in the local runner.
- **Instruction files** are read the same way by every loop given a snapshot.
- **The limits** are `[loops] capability_prompt_tokens` and `capability_answer_tokens`.

### Start a local MCP server

| Module | What it does |
|---|---|
| `services/scrubbed_launch.py` | The argv that starts a `local` MCP server. |
| `services/scrubbed_exec.py` | The launcher that starts it. |

The launcher passes on only the environment variables the person allowed. claudeloop's MCP config uses
it too.

The rest are small records and their errors (`models/`: `*_entry.py`, `*_spec.py`, `*_error.py`).

## `jsonrpc/`

A stdlib JSON-RPC 2.0 implementation, under `src/vibey/jsonrpc/runners/`. It has three parts:

- the line codec (`services/json_rpc_codec.py`, `JsonRpcCodec`);
- the error vocabulary (`models/errors_support.py`, `models/rpc_error.py`, `models/peer_closed.py`,
  `models/peer_cancelled.py`);
- a bidirectional asyncio peer (`services/json_rpc_peer.py`, `JsonRpcPeer`).

It is shared because the family has more than one speaker of the wire format:

- vibey's MCP server (`vibey mcp`);
- its Agent Client Protocol agent (`vibey acp`);
- the local runner's MCP client (SP-LOOPS Phase 5).

One implementation keeps their bytes from drifting apart. vibey holds no copy of its own
(`tests/meta/test_one_jsonrpc_peer.py`).

vibey's application layer may import the error vocabulary (ADR-0017). Every `__init__.py` is empty, so
that import pulls in no `asyncio`.

## `mcp/`

A stdlib MCP client over that peer (SP-LOOPS Phase 5), under `src/vibey/mcp/runners/`.

| Class | What it does |
|---|---|
| `McpSession` | Speaks MCP to one server through a transport. |
| `StdioTransport` | Starts and closes a `local` server. |
| `HttpTransport` | Reaches a `remote` server over MCP's streamable HTTP transport. |
| `HttpOpener` | Opens the connections that `HttpTransport` uses. |
| `McpTransportFactory` | Picks the transport for a configured server. |
| `McpSessionPool` | Holds one session per server for a run. |

**A local server** is a child that leads its own process group. Closing it closes the server's stdin,
waits a grace period, then kills the whole group. Its argv comes from
`capabilities/runners/services/scrubbed_launch.py` (`ScrubbedLaunch`).

**A remote server** is reached under strict limits:

- https only, and no redirect is followed;
- no cookie, credential, environment proxy or environment value is sent;
- the reply is bounded.

**The session pool** starts each server on first use, and restarts a dead one a bounded number of times.
It keeps each remote server's call budget. It closes them all when the run ends, without ever raising.

`models/protocol_support.py` holds the protocol versions. vibey's own MCP server imports them, so both
ends speak from one list.

## `application/` and `infrastructure/`

- `src/vibey/application/runners/` holds the run ports the runners share (under
  `services/interfaces/`). It also holds `services/completion.py`, which adds the done-marker instruction
  to a prompt. That marker is how task completion is detected across turns.
- `src/vibey/infrastructure/runners/services/memory_probe.py` is the family's one reading of how much
  physical memory the machine has. vibey-gh's fit calculus uses it.

## Tests and gates

The shared code is tested with the rest of the repository. From the root:

```bash
uv run mypy --strict src/vibey && uv run lint-imports
uv run pytest --no-cov \
  tests/capabilities tests/jsonrpc tests/mcp
```

CI holds `capabilities/`, `jsonrpc/`, `mcp/`, `application/` and `infrastructure/` to 100% branch
coverage each, over one full run of the suite.

## Where next

- [ADR-0103](../architecture/decisions/0103-the-loop-capability-bundle.md): the loop capability bundle
  this package implements.
- [The local runner's README](https://github.com/the-vibey-project/vibey/blob/develop/docs/qwenloop/README.md):
  how a run uses the skill shelf and the MCP client.
- [ADR-0017](../architecture/decisions/0017-dogfood-the-family-first.md): why the family uses this code
  rather than writing its own.

## Say it in one line

vibey-runners-common is the stdlib-only workshop every vibey loop borrows from: the capability bundle,
JSON-RPC, the MCP client and the shared run ports.
