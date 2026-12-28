# QwenStorm 3.0.0: working material

This folder is the planning record of the QwenStorm for vibey 3.0.0. It is working material, not
reference documentation, so `docs/plans/**` is left out of the site build on purpose.

The QwenStorm brings the code up to the canon ratified in #325, #384, #385, #390 and #392. It also brings it
up to the operator's standards of 2026-09-22:

- the installer installs everything a developer needs on Arch Linux and macOS;
- persistence goes through an ORM, always behind interfaces;
- every interface has a comprehensive in-memory fake, so tests need no outside service.

A *lane* is one piece of the work, with its own spec. A local sovereign loop implements each lane:
gpt-oss:20b on Ollama, one instance per model under sub-doctrine 8.c. Every lane is then reviewed against
its spec and its diff before it becomes a pull request. The first verified wave is
`feat/qwenstorm-3.0.0-wave-1`.

## Reading order

1. `STORM-CONTEXT.md`: the settled law, the standards and the operator's rulings. It overrides everything
   older.
2. `SPEC-TEMPLATE.md` and `EDITING-RULES.md`: what a lane spec contains, and the editing rules every lane
   is given.
3. `specs/ADR-*.md`: the draft ADRs.
   - `ADR-rabbitmq-queue.md` is ADR-0044, already merged.
   - `ADR-test-harness-queue.md` is ADR-0045, amended by `ADR-test-harness-fakes-amendment.md`.
   - `ADR-two-loops.md` is ADR-0046.
   - `ADR-surface-lanes.md` is ADR-0047.
   - `ADR-installer.md` and `ADR-orm.md` are not numbered yet.
4. `specs/<wave>-*.md`: one spec per lane, with each wave's dependency order in `specs/<wave>-queue.txt`.
   The waves are installer, orm, fakes, harness, loops, surfaces, split (the children of oversized
   issues), gap and roadmap.
5. `issue-audit/`: the audit of the issue suite on 2026-09-22.
   - `storm-audit.md`, `roadmap-audit.md` and `gaps.md` hold the findings.
   - `updates/<N>.md` holds the rewritten issue bodies.
   - `storm-disposition.tsv` records what happens to each open issue.
   - `review-followups.md` lists the reconciliations made between waves.
6. `tools/`: the storm machinery. See [Storm tools](#storm-tools).
7. `bench/`: the 2026-09-22 benchmark. See [The benchmark](#the-benchmark).

## Storm tools

Everything here is in `tools/`.

| Tool | What it does |
|---|---|
| `storm-queue.sh` | Runs one lane at a time. |
| `storm-priority.py` | Runs chosen lanes ahead of the rest of the queue. |
| `lane-setup.sh`, `qwenlane.py` | Set up and drive a lane. |
| `lane_environment.py` | Gives a lane's commands their own `.venv`. |
| `lane_watchdog.py` | Bounds each lane attempt in time. |
| `push_gate.py` | The shared push lock as code, and its reaper. |
| `storm_trust.py` | Contains forge text where it enters. |
| `file-suite.py` | Files the suite as issues. It is resumable and paced. |
| `lint-specs.py` | The check run before filing. |
| `storm_durability.py` | The durability gate. |
| `storm_checkpoint.py` | Holds the results file a long measurement resumes from. |

- **`storm-queue.sh`** has an unattended mode, set by an `UNATTENDED` file. It asks `storm_queue.py next`
  what to run. So the runner and the priority CLI share one resolver and cannot disagree.
- **`lane_environment.py`** gives a lane's commands nothing that points outside the lane. It refuses a lane whose
  `python` resolves elsewhere.
- **`lane_watchdog.py`** enforces a per-attempt wall clock, a per-lane wall clock and a stall watchdog,
  declared in `storm.toml` `[lane]`. A hung attempt cannot hold up the one-at-a-time queue.

### `storm_trust.py`: contain forge text

It contains forge text where it enters (sub-doctrine 12.j, ADR-0053):

- A lane starts only when every account that opened, edited or renamed its issue is in
  `[unattended_approval] authors`. That list is read from the integration branch's reviewed history, never
  the working tree.
- The issue then reaches the model only inside a fenced block that states its provenance.
- `lane-verify.py` refuses a lane that touches any `forbidden_paths` entry from the same grant.

The classes are declared in `interfaces/storm_trust_interface.py`.

### `storm_durability.py`: refuse storage that is emptied

It is the durability gate (sub-doctrine 10.h, ADR-0057), and it resolves the storm home:

- `check` refuses with exit 78 when the home, the storm root or a named path lies on storage the
  operating system empties.
- `status` reports each one.
- `worktree NAME` prints where a worktree goes.
- `storm-watch.py` reports it as the `durable` check.

The classes are declared in `interfaces/storm_durability_interface.py`.

### `storm_checkpoint.py`: resume a long measurement

It holds `StepJournal`, the per-step results file a long measurement resumes from. It is declared in
`interfaces/storm_checkpoint_interface.py`.

## The priority lane: `storm-priority.py`

`storm-priority.py` is the priority lane (ADR-0054). It has these commands:

- `push SLUG ISSUE [--deps a,b]` prioritises a lane, first appending it to `queue.txt` if it is new.
- `bump SLUG` prioritises a queued lane.
- `unbump SLUG` undoes that.
- `list` prints the order the storm will run, with blocked and settled lanes and skipped `queue.txt` lines
  marked.
- `reset --reason TEXT` recovers from [an unknown order](#the-way-out-of-order-unknown).

### The contract

The rules are numbered as ADR-0054 numbers them.

1. **Next means next after whatever is running.** A running lane is never interrupted.
2. **Prioritised lanes run first pushed first**, ahead of every other `queue.txt` line. Re-bumping a lane
   keeps its place.
3. **A push also prioritises every dependency that is not yet integrated**, transitively and dependencies
   first, and says what it moved.
   - A dependency that can never finish refuses the push, naming it. That is one that is abandoned, queued
     nowhere, or in a cycle.
   - A lane still starts only once all its dependencies are in `integrated.txt`.
4. **Every caller must run as the account that owns the storm's `queue.txt`**, checked by uid.
   - The name recorded comes from the password database, never `$USER`.
   - With no `--source`, that caller is the operator. Automation passes `--source NAME`, and NAME must be
     listed under `[priority] sources` in `storm.toml`.
   - A process carrying `VIBEY_STORM_LANE`, which every lane command inherits, is refused.
   - Nothing reads a label or an issue to decide priority.
   - No other gate is bypassed. `storm_trust.py` judges a pushed lane's issue when it starts, and
     `lane-verify.py` still refuses forbidden paths.
5. **Every request is recorded**, whether it moved something, moved nothing or was refused.
   - It is one JSON line appended to the priority log, which is `[priority] log` in `storm.toml`, else
     `priority.log` beside the ledgers.
   - It is also one line in `progress.log`, with outside text escaped.
   - Authorisation runs before any lookup.
   - The order is always the log's replay. Nothing is edited in place.
6. **`unbump` undoes exactly what the push or bump moved**, by derivation.
   - The priority lane is exactly the lanes pushed or bumped by name and not since un-bumped, plus all
     their unfinished transitive dependencies, first in first.
   - Un-bumping a lane removes it from that named set. Every lane nothing named still requires leaves with
     it, so no orphan remains.
   - It is refused, naming them, while another named lane depends on it.
   - The `unbump` line records its resulting `removed` list, so replay is exact.
   - A lane bumped by name keeps its place.
7. **`push` enqueues a new lane already prioritised**, in one step. Pushing or bumping a finished lane
   (settled, or run and awaiting review) is a recorded no-op.

### What the authorisation does not do

Lanes run as the operator's uid today. So a lane's process can unset `VIBEY_STORM_LANE`, claim a declared
source, or append to the priority log and `queue.txt` directly.

The marker catches mistakes. It does not contain a hostile lane. A source name identifies automation
without authenticating it. The fix is to run lanes as a separate low-privilege OS user:
`specs/storm-lane-os-user.md`.

### Names, access and exit codes

- **Names.** Slugs, dependencies and source names must match `[A-Za-z0-9][A-Za-z0-9._-]*` with no `..`. A
  `queue.txt` line outside that is skipped, never run, and said in `progress.log`.
- **Access.** Authority is checked before the lock. So a caller without write access to the storm is
  refused (exit 1), not crashed. If the refusal cannot be written, it says "could not be recorded (no
  write access)".
- **Evidence.** `storm-evidence.py` consumes the log by byte offset with the other ledgers. It counts lane
  starts and ends only from `progress.log`.

| Exit | Meaning |
|---|---|
| 0 | Done. |
| 1 | Refused: not authorised. |
| 2 | Refused: cannot be carried out. |
| 3 | Order unknown. |
| 4 | Crashed. |

### How a damaged log is noticed

Replay refuses a malformed entry. That checks shape, not who wrote it.

After every append, a witness records the log's length. It is `.priority.log.witness`, which a
`priority.log*` glob does not match. It is fsynced, and so is its directory. The witness is read under the
same lock as the log, so a read racing an append never reports a false truncation.

The order is unknown when the log is:

- gone after it existed;
- shorter than recorded;
- one whose witness is empty.

The storm then waits and says so. No request, not even a refusal, re-creates the log (exit 3).

### The way out of "order unknown"

Run `storm-priority.py reset --reason TEXT`. The message names it.

Only the operator can run it: the storm owner's uid, never a `--source`, and never from inside a lane. It
works only while the log is NOT readable, because a reset never replaces a readable order.

The reset does this:

1. It keeps the old file, if any, as `priority.log.abandoned-<stamp>`.
2. It starts a new log. The first line is a `reset` event naming the length it abandons and the reason.
3. It rewrites the witness.
4. It says in `progress.log` that the prior priority order was abandoned.

Every lane then runs in `queue.txt` order until pushed again.

This also recovers a fresh storm root whose tracked evidence watermark still carries an offset from an
earlier root. The watermark offset is set aside once the log begins with a reset that abandoned it.
`storm-evidence.py` re-bases on that line and reports the discontinuity as a gap.

## The push lock: `push_gate.py`

**Pushing in this repository.** Every push, by a lane, a tool or a person, uses one recipe:

```bash
python3 <storm>/tools/push_gate.py run -- \
  git push origin HEAD:<branch>
```

It waits for the lock and runs the push in a process group of its own. It logs the output, and always
releases, including on a signal.

- `lane-publish.py` and `storm-snapshot.py` push this way too. A meta test fails any storm tool that builds
  a bare `["git", "push", ...]`.
- From a checkout with no storm, set `VIBEY_PUSH_LOCK` to the machine's shared lock. Without it, the tool
  refuses rather than derive a private lock.
- `status` says who holds the lock and what it is doing.
- `acquire` and `release TOKEN` are the shell form. Only the token's owner can release.

See CONTRIBUTING.md.

The lock is an atomic `mkdir` with an owner record inside (pid, process group, branch, worktree, start
time, uid). It is at `[push_gate] lock` in `storm.toml`, else `.push-lock` beside the storm root. The
classes are declared in `interfaces/push_gate_interface.py`.

### When the reaper acts

The *reaper* frees a lock that a dead or hung push still holds. It is `push_gate.py reap`, with `--dry-run`
to only report. It runs first in every `storm-cycle.py` pass.

It acts on exactly three measured conditions, each declared in `[push_gate]` with a default:

- the holder is gone and nothing of its push still runs, so the lock is released;
- the push's own process group used under `idle_cpu_seconds` (2) of CPU over `idle_window_seconds` (600),
  sampled with `ps -o time` pass by pass;
- it has held the lock past `wall_ceiling_seconds` (3600).

### How it kills a push

1. It writes evidence first: the process tree, the push log's tail, and the suite's stacks. The stacks come
   from `py-spy dump`, or else SIGUSR1, which `tests/conftest.py` arms.
2. It sends SIGTERM to that group.
3. It waits `kill_grace_seconds`.
4. It sends SIGKILL.

It never signals:

- a process outside the group;
- a group taken by `acquire` (the shell's own);
- a group holding a `protected` process such as Ollama or the runner.

Each reap is one line in the append-only reap log. The push reports `reaped: hang` (exit 124), not a test
failure. An unreadable process table (the sandbox refuses `ps`) is reported as unknown, and is never taken
for idle.

### A lock with no owner record

A lock taken the old way, with a bare `mkdir` and no owner record, is traced to its push by process. The
push must meet all of these conditions:

- it is the only `git push` that started within `ownerless_match_seconds` (5) of the lock's mtime;
- it stands in one of `worktree_roots`, or `git -C` points it there (the default root is the lock's own
  directory);
- its process group holds nothing but that push, its descendants, and the shells above it.

A push that meets them is judged by the same idle and ceiling rules. It is killed with evidence first, and
the reaper removes the lock that the dead shell's `rmdir` never reached. A push that does not meet them is
reported as unknown and never killed.

### The reaper's own schedule

The reaper also runs on a schedule of its own, whether or not a storm is running. The unit files are the
tracked templates in `templates/`:

- `push_gate.py install-schedule` installs a launchd agent on macOS, or a systemd user timer on Linux. It
  runs `reap` every `schedule_seconds` (90).
- `uninstall-schedule` removes it, and `schedule-status` reports its state.
- `--target cron` only prints a cron line.

The storm cycle's own step stays in place, but it cannot reap a hang in its own publish step. Only the
schedule can.

A non-blocking reap lock, kept beside the lock, makes two overlapping passes safe: the second stands aside
(exit 3).

### What bounds the reaper

What the reaper believes, and what it records, is bounded (the review of #1105 and #1107).

- **Records.** The owner record is checked field by field. A lock or record that is a symlink or another
  uid's is untrusted and never acted on. The state directory is 0700, and no file is written or read
  through a link.
- **Time.** Holds and idle windows are counted in awake time (CLOCK_UPTIME_RAW on macOS, CLOCK_MONOTONIC on
  Linux), so a laptop's sleep is never a hang.
- **Kills.** A kill is recorded only once the group is seen gone, and only this uid's groups are signalled.
  `protected` matches the program (argv[0]). A group whose members cannot be read is never killed.
- **A second look.** Before any signal, the lock and the traced push are read again under the lock's mutex.
- **Timeouts.** `run --push-timeout` records its own kill as a reap, with evidence.

## The benchmark

On 2026-09-22, gpt-oss:20b on Ollama finished a 10-turn session in 86 s, against 215 s for
Qwen2.5-Coder-14B on llama.cpp.

Both benchmarks in `bench/` resume:

- `bench-run.sh` skips every label whose session is already in `results.jsonl`.
- `host-sweep.py` journals each configuration as it finishes and measures only the rest.

## Where storm work lives, and how often it is saved

### What was lost on 2026-09-24

At about 09:09 EDT the operator's Mac rebooted in the middle of the storm. macOS empties `/private/tmp` at
boot, and so it emptied `/private/tmp/claude-501/storm/`. The storm root, every lane worktree, the push
lock, the benchmark evidence and the scratch probes were all there.

Everything not yet committed was lost: about 1.5 hours of concurrency-sweep measurements, a paper draft and
three lanes of fixes. Only committed work survived. Sub-doctrine 10.h and ADR-0057 are the rule and the
record.

### One declared home

All storm work on a machine lives under the storm home. It is the first of these that is set:

1. `VIBEY_STORM_HOME`;
2. `[paths] home` in the storm root's `storm.toml`;
3. the platform's default.

The defaults are:

- **macOS:** `~/git/vibey-storm`.
- **Linux (Ubuntu LTS, Arch):** `$XDG_DATA_HOME/vibey/storm`, falling back to `~/.local/share/vibey/storm`.
- **Windows** is not supported yet (#1097). The gate refuses there rather than guess.

Under the home:

- The worktrees are `<home>/<name>`.
- The shared push lock and its state are `<home>/.push-lock` and `<home>/.push-lock.gate`.
- A storm root is `<home>/<storm>`, for example `<home>/qwenstorm-3.0.0`. It holds `storm.toml`, the queue,
  the ledgers, `lanes/`, `integration/` and `scratch/`.

To see whether the home and the storm root are durable:

```bash
python3 tools/storm_durability.py status
```

To add a worktree in the right place:

```bash
git worktree add \
  "$(python3 tools/storm_durability.py worktree fix-x)" \
  -b fix/x origin/develop
```

### A gate, not a judgement

`storm-queue.sh`, `lane-setup.sh`, `storm-cycle.py --run` and both benchmarks refuse to start when anything
they would write resolves under a volatile location. They exit 78 and name the key to change.

- Symlinks are followed, so volatile `/tmp` is caught as `/private/tmp`.
- On macOS the volatile locations are `/tmp`, `/var/tmp` and `/var/folders`.
- On Linux the volatile locations are `/tmp`, `/var/tmp` (systemd-tmpfiles), `/dev/shm` and `/run/user/<uid>`.
- On both, `$TMPDIR` and `$XDG_RUNTIME_DIR` count as volatile too.

One class per platform decides both lists (`PlatformStorage` in `storm_durability.py`).

A test's throwaway storm passes only by declaring itself so in its own `storm.toml`, with a reason:
`[durability] disposable = "..."`.

### Moving a storm that is on volatile storage

1. Stop it (`storm-stop.py --stop`).
2. Commit and push what can be pushed.
3. Recreate the storm root under the home, and link `tools/` into it again.
4. Copy the durable record across before starting: `integrated.txt`, `abandoned.txt` and the priority log.
   It is what matters.

`git worktree prune` in the main clone clears the worktrees a reboot already took.

### Commit early, push often

- Commit as soon as a change is coherent, not when it is finished.
- Push work in progress to a draft pull request at least every 30 to 45 minutes.
- A long measurement writes each step to a `StepJournal` as it finishes, and resumes.
- Lanes resume at lane granularity already: a lane without `.qwenstorm/result.json` runs again.

A reboot, a crash or a lost disk then costs minutes of work, not hours. CONTRIBUTING.md has the same rule
for every contributor.

### Why lanes are not pushed as they go

Lane clones have no remote by design (`lane-setup.sh`). So a lane's work reaches a remote only when
`lane-publish.py` publishes it.

An automatic "checkpoint" that pushes a lane's work-in-progress as a `wip:` commit is not built, for two
reasons:

- It would need a remote the lane is deliberately denied.
- Each push also runs the full pre-push gate (minutes, one at a time under the machine's push lock). A red
  WIP cannot pass that gate, and nothing may skip it (12.d).

What protects a lane's uncommitted work instead is that it now lives on durable storage.

### Old paths in the specs

The specs and audit notes here write the storm root as `STORM/`, as `STORM-CONTEXT.md` defines it. Older
copies named a directory under `/private/tmp`, which the reboot emptied. Read those paths as relative to
this folder.
