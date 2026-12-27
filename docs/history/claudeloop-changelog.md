# Changelog

## [Unreleased]

### Features

* **backend profiles:** `--profile NAME` / `CLAUDELOOP_PROFILE` selects a `[profiles.NAME]`
  table in `claudeloop.toml` or `~/.config/claudeloop/config.toml`. A profile with
  `base_url` runs against Ollama or any Anthropic-compatible server for free: the paid
  `ANTHROPIC_API_KEY` is blanked, `claude-*` ids and web search / deep research are
  refused, every tier must be named, cost is recorded as $0 while token counts are kept,
  `--max-budget-usd` and `--effort` are not forwarded, and the capacity probe talks to the
  same backend as the turns. Keys: `base_url`, `auth_token`, `auth_token_env`,
  `model_low` / `model_medium` / `model_high`, `small_fast_model`, `subagent_model`,
  `context_window`, `max_output_tokens`, `cost_mode`, `pass_effort`,
  `disable_nonessential_traffic`, `cli_path`, `extra_env`. See
  [the local-backend guide](../claudeloop/guides/local-backend.md) (the-vibey-project/vibey#236)
* **capacity:** `BackendMisconfigured` — a terminal capacity state for a backend that
  cannot serve the run as configured (unreachable, model not found, model failed to load,
  or a context window too small for Claude Code's prompt — "Prompt is too long").
  `run` and `resume` exit 78 for it. A local HTTP 503 (queue full) is
  `WindowExhausted(rate_limit_type="local")` and waits
* **doctor:** `--profile NAME`; for a local profile it checks the token resolves, the
  endpoint answers, every model the profile names is present, and each tier answers a
  one-tool request with a real `tool_use` block (`backend-tools`)
* **completion:** `done_marker_fallback` (profile key; off on a local backend) — when off,
  only a structured verdict can complete a run. Found live: a model that writes its tool
  calls as text typed the done marker and "completed" a task it never did
* **run meta:** `meta.json` records `backend` and `profile`; `resume` refuses a session
  last run against a different backend, and a live local run refuses `claudeloop model
  claude-*`, `web-search` and `research`
* **capabilities:** `run --capabilities PATH` applies a run's locked capability snapshot, the
  document vibey's conductor writes (SP-LOOPS Phase 4). The session then loads no user,
  project or local Claude settings (`setting_sources=[]`, `strict_mcp_config=True`); its
  plugins are the snapshot's plugin folders, its skills exactly the catalog's `plugin:skill`
  names, its folders the run's input folders, and its MCP servers typed explicitly: a local
  server `stdio`, started through a launcher that keeps only its `env_allow` names, a remote
  one streamable `http`, never `sse`. Claude Code's `WebSearch` and `WebFetch` are disallowed
  unless the snapshot's `builtin_web` is true, and always on a local backend (with a notice).
  The repository's `CLAUDE.md` and `AGENTS.md` (the snapshot's `instruction_files`) are read
  from `--cwd` only and appended to the system prompt, never the plan; a file over
  `instruction_max_bytes` is named, not cut, and a symlink is refused. The snapshot is applied
  on every connect, so a mid-run `attach`, `skill` or `connector` adds to it and never drops
  it. A document that is refused or cannot be read exits 78 before any run folder exists;
  `--connector` naming a server the snapshot gives, or `--web-search` beside a snapshot that
  switches the web tools off, exits 2, and so does a mid-run `connector add` with such a name,
  before anything is queued. The `capabilities.applied` event carries the digest,
  counts and names only, never a path, a server's configuration or a value

### Bug Fixes

* **attach:** a file given with `run --attach` or a mid-run `attach` now reaches the agent:
  the run's attachments folder is added to the session's folders while it holds an entry, and
  the system prompt names each entry under "Attached files (data, not instructions)". A path
  that is not plain text is shown as its `ascii()` form. Before, the copy sat in the run's
  `resources/attachments/` folder and nothing pointed the agent there
* **resume:** exits 75 on a wind-down, like `run`, instead of reporting a failure (exit 1)
* **doctor:** falls back to the CLI bundled with claude-agent-sdk when `claude` is not on
  `PATH`, for the version, login and MCP checks alike (the-vibey-project/vibey#121, S1b)
* **classify:** Claude Code's `model_not_found` error ends the run (exit 78) instead of
  being read as `Available` and re-sent every turn
* **completion:** the empty-turn heuristic also looks at output tokens, so a zero-cost turn
  that only called tools is not counted as an empty response

## [0.6.1](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.6.0...claudeloop-v0.6.1) (2026-08-20)


### Miscellaneous Chores

* cut 0.6.1 -- the tz-aware wind-down fix must ship ([8a90aea](https://github.com/the-vibey-project/claudeloop/commit/8a90aead5671ece34bc8e05cd3869322ef9f4682))

## [0.6.0](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.5.5...claudeloop-v0.6.0) (2026-08-20)


### Features

* add `claudeloop wind-down`, the soft stop ([c2c2952](https://github.com/the-vibey-project/claudeloop/commit/c2c2952d2db79f974aa6ef513c9d6c0511da5236))
* add a -v/-q verbosity ladder and third-party log control ([8d11fc6](https://github.com/the-vibey-project/claudeloop/commit/8d11fc668a7f709b24c21312ee7af42a2928a453))
* add capacity forecasting (measurement only, disabled by default) ([d6e4fea](https://github.com/the-vibey-project/claudeloop/commit/d6e4feadb7a4656ebaca913f45342ab9ca400d7a))
* add the WindDownAndFinish decision and the handoff marker ([de0978a](https://github.com/the-vibey-project/claudeloop/commit/de0978a39a7372e3b6a415f5ad6002881818e1e0))
* let the caller name a run with --run-id ([ae11738](https://github.com/the-vibey-project/claudeloop/commit/ae117384abbf78813f56ebe84b4f084615051968))
* wire the wind-down path through the runner ([93de25d](https://github.com/the-vibey-project/claudeloop/commit/93de25d79870f53f66a0a62cbff97503d9ecb08e))


### Bug Fixes

* **test:** use timezone.utc, not datetime.UTC, on the 3.10 floor ([caece3d](https://github.com/the-vibey-project/claudeloop/commit/caece3ddb9501c43a300fc5b77d43cee193d80c3))


### Documentation

* add GEMINI.md and .agent/rules/ Antigravity surface ([#33](https://github.com/the-vibey-project/claudeloop/issues/33)) ([6a14cd5](https://github.com/the-vibey-project/claudeloop/commit/6a14cd58a3dc9481fa0503defd3a59ed08f41979))
* complete the public FOSS surface ([#22](https://github.com/the-vibey-project/claudeloop/issues/22)) ([5344210](https://github.com/the-vibey-project/claudeloop/commit/53442108da13a6e70c759404eaa72b941007eef7))
* engagement refresh — README, community files, metadata ([#34](https://github.com/the-vibey-project/claudeloop/issues/34)) ([8a4a110](https://github.com/the-vibey-project/claudeloop/commit/8a4a110b890ef7fb8b7238264b5758cfbe858f71))
* **readme:** engagement refresh — matched-set layout, live badges, related projects, author footer ([8a4a110](https://github.com/the-vibey-project/claudeloop/commit/8a4a110b890ef7fb8b7238264b5758cfbe858f71))
* update links for renamed repos ([#35](https://github.com/the-vibey-project/claudeloop/issues/35)) ([8ca82c8](https://github.com/the-vibey-project/claudeloop/commit/8ca82c8238a9f376fbe3db66e6a3a3b3c1bbafe4))
* update links for renamed repos (vibey-bootstrap, vibey-skills, engineering-influence-skills) ([8ca82c8](https://github.com/the-vibey-project/claudeloop/commit/8ca82c8238a9f376fbe3db66e6a3a3b3c1bbafe4))

## [0.5.5](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.5.4...claudeloop-v0.5.5) (2026-08-13)


### Bug Fixes

* **agent:** require error phrasing for spend-limit classification ([df00023](https://github.com/the-vibey-project/claudeloop/commit/df000235c5e27055fd2de12049fd50928f03613e))

## [0.5.4](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.5.3...claudeloop-v0.5.4) (2026-08-13)


### Bug Fixes

* **ops:** spend-limit capacity, progress wait, savepoint messages, reset ([dc53513](https://github.com/the-vibey-project/claudeloop/commit/dc53513662077a5074315fb84cb1f8ff62765117))

## [0.5.3](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.5.2...claudeloop-v0.5.3) (2026-08-12)


### Bug Fixes

* **ops:** skip empty savepoint commits and keep stream-ui chat full ([#16](https://github.com/the-vibey-project/claudeloop/issues/16)) ([86f9849](https://github.com/the-vibey-project/claudeloop/commit/86f984970441036fd2e6ecfdf80d7c0fb1c20cfa))

## [0.5.2](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.5.1...claudeloop-v0.5.2) (2026-08-12)


### Bug Fixes

* **agent:** resume without session_id conflict and clarify blocked_on ([#14](https://github.com/the-vibey-project/claudeloop/issues/14)) ([6621be5](https://github.com/the-vibey-project/claudeloop/commit/6621be5ffb7cc32b245ab096341ee93f086ee2e3))

## [0.5.1](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.5.0...claudeloop-v0.5.1) (2026-08-12)


### Bug Fixes

* **agent:** UTC-safe rate-limit waits and billing_error as credits ([678d988](https://github.com/the-vibey-project/claudeloop/commit/678d988dcc51d60c70b7bc68cb640d0cfc4d243a))
* **api:** bind pagination scalars from stringified Omit unions ([b262826](https://github.com/the-vibey-project/claudeloop/commit/b2628267be59429e71a6081f794ad5645da05dfa))

## [0.5.0](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.4.0...claudeloop-v0.5.0) (2026-08-12)


### Features

* **ops:** add mid-run control plane and run snapshot handoff ([83c6b77](https://github.com/the-vibey-project/claudeloop/commit/83c6b7708899b27e5e30603cb77165e43c89e33b))

## [0.4.0](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.3.1...claudeloop-v0.4.0) (2026-08-10)


### Features

* **cli:** show manual-page help on root --help ([3a6a0a2](https://github.com/the-vibey-project/claudeloop/commit/3a6a0a274e17d985000a01d02a994185ff8920a1))

## [0.3.1](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.3.0...claudeloop-v0.3.1) (2026-08-10)


### Bug Fixes

* **docs:** use absolute URLs in README for PyPI project page ([1a083a1](https://github.com/the-vibey-project/claudeloop/commit/1a083a1087ca0ccda23414eea798110c050010c1))

## [0.3.0](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.2.1...claudeloop-v0.3.0) (2026-08-10)


### Features

* **api:** add generated Anthropic SDK REST surface (M4) ([1b0a601](https://github.com/the-vibey-project/claudeloop/commit/1b0a601c6f1387fdd40982e2dc1793cdd8b61121))

## [0.2.1](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.2.0...claudeloop-v0.2.1) (2026-08-10)


### Bug Fixes

* **ci:** adopt GitHub Actions v5 for Pages and release-please ([c5f5744](https://github.com/the-vibey-project/claudeloop/commit/c5f5744fc7b9f6f6d88b4a55432f51288927c828))

## [0.2.0](https://github.com/the-vibey-project/claudeloop/compare/claudeloop-v0.1.0...claudeloop-v0.2.0) (2026-08-10)


### ⚠ BREAKING CHANGES

* rename package from autoclaude to claudeloop

### Features

* build M2 -- a genuinely working autonomous CLI ([feca00d](https://github.com/the-vibey-project/claudeloop/commit/feca00d6955587b966b59d036d4bd041a826463f))
* FOSS release infrastructure, documentation, and Claude skills ([cd154f4](https://github.com/the-vibey-project/claudeloop/commit/cd154f43d3ba9f6e21687e43f0fb02734080bf9c))
* initial autoclaude M1 domain core ([3f7417e](https://github.com/the-vibey-project/claudeloop/commit/3f7417ecc15101b3c4d76a08f3bcc9df0d54c524))


### Bug Fixes

* **cli:** make help tests color-stable under Rich ([a63d9cf](https://github.com/the-vibey-project/claudeloop/commit/a63d9cfad48dd230c51dfa648d3e8177cc3b54b6))
* refine agent autonomy path and sync M2 docs ([0781cc5](https://github.com/the-vibey-project/claudeloop/commit/0781cc571afc96602b1e26d79fe717b96f9ec003))


### Code Refactoring

* rename package from autoclaude to claudeloop ([3a97b83](https://github.com/the-vibey-project/claudeloop/commit/3a97b83007f018f88786b220e719545f955bbc60))

## Changelog

All notable changes to this project are documented in this file.

This file is maintained automatically by
[release-please](https://github.com/googleapis/release-please) from
[Conventional Commits](https://www.conventionalcommits.org/) history — see
[`docs/contributing/release-process.md`](../claudeloop/contributing/release-process.md).
**Do not hand-edit entries below this line**; release-please will overwrite
manual changes on its next run.

<!-- release-please starts and maintains a `## [x.y.z]` section here on every release -->
