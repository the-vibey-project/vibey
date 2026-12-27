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

The design behind these releases is written up as a research paper —
[PDF](https://the-vibey-project.github.io/vibey/main/paper.pdf) ·
[HTML](https://the-vibey-project.github.io/vibey/main/paper/) — and the complete documentation is
published as a book — [PDF](https://the-vibey-project.github.io/vibey/main/book.pdf) ·
[EPUB](https://the-vibey-project.github.io/vibey/main/book.epub).

## [Unreleased]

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
