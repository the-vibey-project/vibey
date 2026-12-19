---
id: skill-3-operator-workflow-in-chat-b1e30cb405
purpose: 3 operator workflow in chat
source: src/vibey_tools/skills/plugins/vibey/skills/vibey-chat-driver/SKILL.md
requires: ["skill-2-security-boundary-the-scoped-agent-principal-046fb6537a"]
links: ["skill-4-driving-vibey-over-acp-zed-and-other-acp-clients-9cb332ba44"]
---

## 3. Operator Workflow in Chat

### Step 1: Orient (`vibey_projects` and `vibey_gates`)
At the start of a session or when the user asks "what is vibey doing?":
To say how a project is going, call `vibey_digest` (`project_id` is optional; it reads the newest project): one call returns a few plain sentences in `text` and a small structured summary of what is running, the latest events and each open gate, so you need not stitch the calls below together. A gate it marks `answerable_here: false` spends money or opts into deployment: tell the person to run its `host_command` (`vibey answer <gate id>`) on the host; you cannot answer it.
1. Call `vibey_projects` to list active projects, their current phase, and `open_gates` count.
2. Call `vibey_gates` to see any parked human gates waiting for a decision.
3. Call `vibey_status` with `project_id` for the active project to inspect cycle progress, queue depth, and engine circuit health (`gptossloop`, `claudeloop`, `codexloop`, `qwenloop`).

### Step 2: Start or Resume Work (`vibey_start_project`, `vibey_start_work`, `vibey_pause_work`)
- When the person asks vibey to build something ("use vibey to build me a mobile app for ordering pizza online"), or you are asked to kick off a new project from a description: call `vibey_start_project(name="<slug>", intake="<requirements>")`, then `vibey_start_work(project_id="<uuid>")`. The project starts at once: do not ask "shall I start?" first. A start is reversible (`vibey_abandon_project`, dry run first), and DESIGN's questions are where the person confirms what is built.
- To pause or resume a project's background worker: call `vibey_pause_work` or `vibey_start_work`.

### Step 3: Resolve Human Gates (`vibey_answer_gate`)
When a project parks on a human gate:
1. Read the gate's `kind`, `prompt`, and `options` from `vibey_gates`.
2. Present the decision clearly to the user in chat (or apply the user's stated decision).
3. Call `vibey_answer_gate(gate_id="<uuid>", answer={...})`:
   - Design interview gate: `{"answers": {...}}` or `{"accept_defaults": true}`
   - Review verdict gate: `{"verdict": "accept"}` or `{"verdict": "changes", "feedback": "..."}`
   - Choice gate: `{"choice": "<option>"}`
4. Four steps the chat cannot finish alone. Name the host command and let the person run it:
   - A `budget_exhausted` gate spends money, and its answer covers that one job only: the next work item parks a new gate until the project cap is raised with `vibey budget set PROJECT_ID --max-cycle-dollars N`, after which `vibey answer GATE_ID --raw '{}'` resumes.
   - DESIGN to BUILD is accepted on the host, with no chat tool: `vibey design accept PROJECT_ID --no-visual`. `vibey_digest` says so when a project is in DESIGN with no question open.
   - DESIGN asks one question per turn; relay each gate and answer only from what the person says.
   - REVIEW's deployment choice (`local_only` or `deploy`) is the person's decision: relay it, never pick for them, and name `vibey answer GATE_ID --choice local_only` or `--choice deploy`. ACP refuses it; over MCP only your instructions stop you.

### Step 4: Inspect the Queue, Ledger, and Health
- `vibey_queue(project_id="<uuid>")` — see queued and leased jobs in claim order.
- `vibey_ledger(project_id="<uuid>", text="...", kind=["..."], limit=50)` — search the append-only audit ledger.
- `vibey_budget(project_id="<uuid>")` — check cycle and project spend against caps.
- `vibey_loops`, `vibey_lanes`, `vibey_doctor` — inspect local/paid engine availability, active runner lanes, and hub readiness.

### Step 5: Look Something Up (`vibey_search`, `vibey_fetch`)
- `vibey_search(query="...", limit=5, project_id="<uuid>")` — the hub asks its local SearXNG first and Brave only as a backup (the hub holds the key; you never need one). The answer names the `backend`, and a `notice` the first time the hub used Brave.
- `vibey_fetch(url="https://...", project_id="<uuid>")` — one public page as text. Private, loopback, link-local and metadata addresses, other schemes, compressed answers and PDF or other binary types are refused (a `422` saying `refused: ...`); that is the guard working, never something to route around.
- Pass the `project_id` you are working on, so the use is recorded on that project's ledger too (the latest project's always has it). Each principal has an hourly budget (`[web] searches_per_hour`, `fetches_per_hour`); a `429` names it. Engine sessions' searches and fetches count against the agent's hourly budget too (each session also has its own cap), so a `429` can come from BUILD runs' use in the same hour. With no project at all the hub refuses (`503`) rather than search unrecorded.
- If neither tool is listed, the operator has not granted the agent `web` (`[hub] agent_scopes`); say so rather than reaching for another way.

---
