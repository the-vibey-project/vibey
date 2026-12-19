---
description: Install vibey, connect it to the chat or editor agent you already use, say one sentence such as "use vibey to build me a mobile app for ordering pizza online", and follow what happens until the work is reviewed.
---

# Say it in one sentence

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** Install vibey, run `vibey connect`, then tell the agent you
> already use: "use vibey to build me a mobile app for ordering pizza online". vibey starts a
> project, asks its design questions in your chat, builds on its own, and brings the result back
> for your review. A question that spends money, the choice to deploy, and accepting the design
> are done on your own computer (`vibey answer <gate id>`, `vibey design accept`), never by the
> agent. About 15 minutes the first time, plus the model
> download of roughly 12 GB if you use the local engine.

## The lesson

Daniel had a chat window open and a sentence he did not know how to start.

**Daniel:** Professor, I do not want to learn a tool. I want to say what I want to the assistant I
already talk to.

**Professor Feynman:** Then think of ordering at a restaurant. You tell the waiter what you
want; you do not walk into the kitchen. The assistant is the waiter, vibey is the kitchen, and
`vibey connect` is how the waiter learns where the kitchen door is.

**Daniel:** And the bill?

**Professor Feynman:** The waiter cannot sign it. When vibey has to ask about money, the
question comes to you at the host computer, and only you answer it.

## Do it

Checked against vibey's source on `develop`; each client's own screens were not tested here.

1. **Install vibey.** One command, from [the install guide](install.md):

   ```bash
   curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh -s -- --full
   ```

   It ends with `vibey is installed.` and a short list headed `Still yours to do:`. Do what that
   list says, then open a new terminal.

2. **Connect your agent.** `vibey connect` shows what it would write and asks before it writes:

   ```bash
   vibey connect
   ```

   To connect one client, give its id: `vibey connect --client claude_code --yes`. The ids are
   `claude_code`, `claude_desktop`, `codex`, `cursor`, `vscode`, `gemini_cli` and `zed`, and
   [the ACP and MCP guide](acp.md#connect-your-client) says what each one writes. Claude Code and
   VS Code read a project file, so run their command from the folder you will work in.

3. **Start the hub and say where projects live.** An MCP client talks to vibey's hub, and the
   hub makes each project in a folder you name. In a terminal where `VIBEY_PG_URL` is set:

   ```bash
   vibey hub start
   ```

   Add this to your own `vibey.toml` (macOS `~/Library/Application Support/vibey/vibey.toml`,
   Linux `~/.config/vibey/vibey.toml`), then run `vibey hub stop && vibey hub start`:

   ```toml
   [hub]
   projects_root = "~/vibey-projects"
   ```

   Zed's first session starts the hub for you; starting a project goes through the hub there too, so set `projects_root` as well.

4. **Say it.** Open the client you connected, restart it if it was open, and type:

   ```text
   use vibey to build me a mobile app for ordering pizza online
   ```

   You should see the agent call vibey and name the new project.

## What happens next

- **vibey starts a project from your sentence.** Your words become the project's intake, and the
  agent picks a short folder name. A start is reversible: `/abandon` in the chat, or
  `vibey abandon PROJECT_ID --reason "..." --dry-run` in a terminal, shows what would be
  cancelled first.
  There is no "shall I start?" turn: the sentence is the go-ahead, and the design questions
  that follow are where you confirm what gets built.
- **Design questions come to the chat, one per turn.** vibey interviews you until the
  specification is precise. The agent relays each question and answers it only from what you
  tell it.
- **You accept the design on your own computer.** When the questions are answered and the spec
  is ready, run `vibey design accept PROJECT_ID --no-visual`. This is a host command with no chat
  tool behind it, because it starts the paid build; the agent can tell you when it is waiting
  (ask "how is it going?").
- **Building runs unattended.** Workers run the engines in the background. Nothing waits for
  you.
- **You review at the end.** Review is a gate that is yours: you read the result and answer.
- **Whether to deploy is yours, on the host.** After review, vibey asks "deploy, or stay
  local?". Answer `vibey answer GATE_ID --choice local_only` to stay local, or
  `--choice deploy`. Nothing is deployed unless you say so.
- **A question that spends money waits for you at the host.** The agent holds no `spend`
  permission, so a budget or deployment-spend question never reaches it. Run `vibey gates` to
  see it and `vibey answer GATE_ID ...` to answer it.
- **A budget answer covers one job.** If the budget gate comes back after you answered it, the
  project's cap did not change. Raise it with
  `vibey budget set PROJECT_ID --max-cycle-dollars N`, then answer the gate with
  `vibey answer GATE_ID --raw '{}'`.

## Check progress, or stop

| You want | In the chat | In a terminal |
|---|---|---|
| See where it is | ask "what is the status of my vibey projects?" | `vibey projects`, then `vibey status PROJECT_ID`; `vibey watch` follows it live |
| See what waits on you | ask "does vibey have any open questions?" | `vibey gates` |
| Pause the work | ask it to pause the project | `vibey recover --project PROJECT_ID --stop-workers` |
| Resume | ask it to start the work again | `vibey retry PROJECT_ID --keep-workers --start-worker` |
| Unwind a project | ask it to abandon the project; it shows a dry run first | `vibey abandon PROJECT_ID --reason "..."` |

Unwinding stops vibey's work and keeps the files already written.

## Daniel's teach-back

**Daniel:** I install vibey with one command, run `vibey connect` so my agent knows about it, make
sure the hub is up, and say what I want. vibey asks me the design questions through my agent,
waits for me to accept the design with `vibey design accept`, builds without me, and stops at
review. Anything that spends money, and the choice to deploy, I answer myself on my own computer
with `vibey answer`.

**Professor Feynman:** Yes. One addition: the hub and the folder for projects are the part people
forget. If the agent says it cannot start a project, check those first.

## The details

- Every client, its file and its protocol: [Drive vibey from your editor or chat](acp.md).
- The tools an MCP client gets, its scopes, and what the hub refuses it:
  [Let another LLM drive vibey](drive-from-an-llm.md).
- Every surface side by side, with pause, resume and unwind: [Drive a project](drive-a-project.md).
- Giving a project material to work from: `vibey inputs add` in
  [Drive a project](drive-a-project.md#starting-and-talking-to-it).

## When it goes wrong

| What you see | What it means | What to do |
|---|---|---|
| The agent has no vibey tools | The entry was not written, or the client was not restarted | `vibey connect --client <id> --dry-run`, then restart the client. `vibey doctor` lists each client's entry. |
| The agent says it cannot reach vibey | The hub is not running | `vibey hub start`, then `vibey hub status`. |
| Starting a project is refused and names a setting | `[hub] projects_root` is not set | Add it as in step 3 and restart the hub. |
| A question about spending never reaches the chat | By design | `vibey gates`, then `vibey answer GATE_ID ...` on the host. |
| Design is quiet and nothing is building | The design is waiting for you to accept it on the host | `vibey design accept PROJECT_ID --no-visual` |
| The budget question comes back after you answered it | A gate answer covers one job, not the project's cap | `vibey budget set PROJECT_ID --max-cycle-dollars N`, then `vibey answer GATE_ID --raw '{}'`. |
| Anything else | | `vibey doctor` prints the same checks in a terminal. |

## Where next

- [Drive vibey from your editor or chat](acp.md): ACP for Zed, MCP for the rest, and what the first
  Zed session sets up.
- [Drive a project](drive-a-project.md): the same actions from a terminal.

## Say it in one line

Install vibey, run `vibey connect`, and tell your agent "use vibey to build me ..."; vibey asks, builds and brings the result back for your review, and you answer any question about money on your own computer.
