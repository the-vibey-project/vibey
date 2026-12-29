---
description: Start vibey projects, answer their questions and follow their progress from a TypeScript or JavaScript program on Node, with no Python to write.
---

# Use vibey from TypeScript or JavaScript

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** The `vibey-engine` npm package gives a Node program the `vibey` command and a typed
> client. Install it, set one folder, and a 20-line program starts a project and answers its questions.
> It is **not on npm yet**, so step 1 builds it from a clone. Allow about 10 minutes, plus
> [installing vibey](install.md) if you have not.

This page is for web and Node developers. You need **Node 22.18 or newer** on macOS or Linux, PostgreSQL
14 or newer, and Claude Code signed in. It runs on a server, never in a web page.

## How it works

vibey's engine is a Python program with a local service, the **hub**. The package finds the engine, asks it
where the hub is, and calls the hub's API. It holds no vibey logic, so your program gets the same
behaviour as `vibey` in a terminal.

It presents the hub's **agent token**, which may look, answer questions that cost nothing, and start or
pause work. Building runs your coding engine, Claude Code by default, and uses that account. **There is no
spending cap until you set one**: `vibey budget set --max-cycle-dollars 10`.

## Do it

1. **Get the package.** From a clone of vibey, pack it:

   ```bash
   git clone https://github.com/the-vibey-project/vibey.git
   cd vibey/clients/typescript && npm ci && npm pack
   ```

   Then install the file it names, in your own project:

   ```bash
   npm install /path/to/vibey/clients/typescript/vibey-engine-<version>.tgz
   ```

   Once it is published, `npm install vibey-engine` replaces both.

   Check it with `npx vibey-engine doctor`. If you have no engine, it shows the install command and asks
   first. You should see one line per check.

2. **Say where projects live.** Your program sends a name, and the hub chooses the folder. Add this to
   your own `vibey.toml`, or create it: `~/Library/Application Support/vibey/vibey.toml` on macOS,
   `~/.config/vibey/vibey.toml` on Linux.

   ```toml
   [hub]
   projects_root = "~/vibey-projects"
   ```

   A hub that is already running reads it after `vibey hub stop && vibey hub start`.

3. **Write the program.** Save this as `start.mts`:

   ```ts
   import { SpendNeedsHost, Vibey } from "vibey-engine";

   const vibey = await Vibey.connect({ startHub: true });
   const project = await vibey.projects.create({
     name: "greeter",
     intake: "A command-line program that greets a person by name.",
   });
   console.log(`started ${project.id}`);

   for await (const event of project.events()) {
     console.log(event.seq, event.phase, event.kind);
     for (const gate of await project.gates()) {
       console.log(gate.summary.prompt);
       if (gate.summary.kind !== "question") continue;
       try {
         await gate.answer({ accept_defaults: true });
       } catch (error) {
         if (!(error instanceof SpendNeedsHost)) throw error;
         console.log(`Answer this one yourself: ${error.command}`);
       }
     }
   }
   ```

4. **Run it.**

   ```bash
   node start.mts
   ```

   You should see the project's id, then a line for each thing that happens. It accepts every suggested
   answer; show `prompt` to a person instead when the answers matter. Press **Ctrl+C** to stop watching:
   the project carries on.

5. **Accept the design.** Nothing is built until someone does. When no question is left:

   ```bash
   npx vibey-engine design accept PROJECT_ID --no-visual
   ```

   From code, that is `await vibey.engine.run(["design", "accept", project.id, "--no-visual"])`.

## The details

### Answering a gate

A gate is a question that waits for an answer. `gate.answer()` takes the object vibey expects for its kind:

| Gate | Answer |
|---|---|
| A design interview (`question`), every suggested answer | `{"accept_defaults": true}` |
| A design interview, specific answers | `{"answers": {"QUESTION_ID": "answer"}}` |
| A review (`approval`) | `{"verdict": "accept"}`, or `{"verdict": "changes", "feedback": "..."}` |
| A choice (`choice`) | `{"choice": "OPTION"}`, one of the gate's `options` |

[`vibey gates`](../reference/cli.md#vibey-gates-project_id) lists the rest. An interview reads only the
first two shapes: any other answer counts as leaving every question unanswered.

### Following a project

`project.events()` reads the ledger in order and keeps waiting. `{ follow: false }` stops once caught up.
To carry on after a restart, save the last `seq` and pass it as `{ after: seq }`: nothing is skipped or
repeated. Pass an `AbortSignal` as `signal` to stop it. For one plain-words summary, use
`(await project.digest()).text`.

### Errors

| Error | When | What it carries |
|---|---|---|
| `SpendNeedsHost` | The gate spends money | `command`, `gateId` |
| `HubError` | The hub refused the call, or did not answer (`status` 0) | `status`, `detail` |
| `VibeyError` | Anything else, and the parent of both | `exitCode` |

### In Next.js, or any web application

Call it from a route handler or a server action, and send the browser only what it needs:

```ts
// app/api/projects/route.ts
import { Vibey } from "vibey-engine";

export async function GET(): Promise<Response> {
  const vibey = await Vibey.connect();
  return Response.json(await vibey.projects.list());
}
```

Put your own sign-in in front of it. Anyone who reaches that route acts with your agent's permissions. The
hub must run on the same computer, so this suits a server you run, not a serverless host.

### What it cannot do

- **Spend money.** A gate that spends, and the "deploy or stay local" choice, belong to the person at the
  computer. The error carries the `vibey answer` command to run.
- **Move work up the queue or raise a cap.** The agent token does not hold those permissions, so the hub
  answers HTTP 403.
- **Pair devices, or use workflows, ACP sessions or metrics.** These are not in this version.
- **Reach another computer.** It talks to the hub on this one only.

The [hub API](../reference/hub-api.md) page lists every scope and route.

## When it goes wrong

| What you see | What it means | What to do |
|---|---|---|
| Exit code 78 and an install command | No engine is installed, and there is no terminal to ask on. | Run `vibey doctor` in a terminal and say yes, or set `VIBEY_ENGINE_INSTALL=yes`. |
| `the hub is stopped` | Nothing is serving on this computer. | `vibey hub start`, or let the program start it as step 3 does. |
| `the hub did not start` | Usually `VIBEY_PG_URL` is not set where the program runs. | `vibey doctor` names what is missing ([Install](install.md#read-what-vibey-doctor-says)). |
| Creating a project is refused | `[hub] projects_root` is empty, or the hub started before you set it. | Do step 2, then `vibey hub stop && vibey hub start`. |
| The project stays in DESIGN | It is waiting for an answer, or for you to accept the design. | `vibey gates`, then `vibey design accept PROJECT_ID --no-visual`. |
| `vibey-engine runs on a server, not in a web page` | A client component imported it. | Move the import to server code. |

## Where next

- [Install](install.md): PostgreSQL, the database and the rest of what the engine needs.
- [Drive a project from anywhere](drive-a-project.md): what happens after the design is accepted.
- [Hub API](../reference/hub-api.md): every operation and field, for all the clients.

## Say it in one line

`Vibey.connect()`, `projects.create()` and `gate.answer()` run vibey from Node; a person still accepts the
design and pays the bill.
