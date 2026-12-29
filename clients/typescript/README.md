# vibey-engine for JavaScript and TypeScript

Run [vibey](https://the-vibey-project.github.io/vibey/) and build on it from Node, without writing
Python. This package holds the `vibey` command and a typed client of vibey's local hub. It holds no
engine logic: the engine is the Python package of the same name and version, which this package
installs with [uv](https://docs.astral.sh/uv/) after asking.

> Not published to npm yet.

## What you still need

- **PostgreSQL 14 or newer.** vibey's queue lives there.
- **An engine CLI**, by default [Claude Code](https://claude.com/claude-code), signed in.
- **A first-time setup**: the database DSNs, `vibey migrate`, and a message broker or
  `VIBEY_SURFACES_TRANSPORT=direct`. `npx vibey-engine doctor` says what is missing.
- **macOS or Linux** (Windows only through WSL), and **Node 22 or newer**.
- **A server.** This package does not run in a web page.

## The command

```bash
npx vibey-engine doctor
```

It runs the `vibey` you already have. If you have none, it shows the `uv tool install` command and
asks. Without a terminal it installs only when `VIBEY_ENGINE_INSTALL=yes`, and otherwise exits 78.
If uv is missing too, it downloads one pinned uv release and checks its SHA-256 first.
`VIBEY_ENGINE_BIN` names an engine to use instead.

## The library

[The guide](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/use-from-typescript.md) goes step by step, and lists the answer each gate takes.

```ts
import { SpendNeedsHost, Vibey } from "vibey-engine";

const vibey = await Vibey.connect({ startHub: true });
const project = await vibey.projects.create({ name: "greeter", intake: "A CLI that greets." });

for (const gate of await project.gates()) {
  if (gate.summary.kind !== "question") continue; // a review or a choice takes another answer
  try {
    await gate.answer({ accept_defaults: true });
  } catch (error) {
    if (!(error instanceof SpendNeedsHost)) throw error;
    console.log(`Run this on the computer: ${error.command}`);
  }
}

for await (const event of project.events({ follow: false })) {
  console.log(event.seq, event.kind);
}

// Whatever the hub does not carry is the command line's.
await vibey.engine.run(["design", "accept", project.id, "--no-visual"]);
```

Creating a project needs `[hub] projects_root`: the computer chooses the folder. The hub reads it from
your own `vibey.toml`, not a project's: `~/Library/Application Support/vibey/` on macOS,
`~/.config/vibey/` on Linux.

```toml
[hub]
projects_root = "~/vibey-projects"
```

In a Next.js application, call it from a route handler or a server action and give the browser only
what it needs:

```ts
// app/api/projects/route.ts
import { Vibey } from "vibey-engine";

export async function GET(): Promise<Response> {
  const vibey = await Vibey.connect();
  return Response.json(await vibey.projects.list());
}
```

Add your own sign-in in front of such a route. Anyone who reaches it acts with your agent's scopes.

## What it can and cannot do

The client presents the hub's agent token. It can look, answer, and start and pause work. It cannot
answer a gate that spends money, raise a cap, or pair devices. It calls the hub on this computer's
loopback address only. Pairing, workflows, ACP sessions and metrics are not in this version.

## Developing

```bash
npm ci && npm ci --prefix generator
npm run generate   # after docs/reference/hub-api.json changes
npm test
```

## Governance and licence

MIT. The project is run under its published
[doctrines](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/doctrines.md) and
[constitution](https://github.com/the-vibey-project/vibey/blob/develop/docs/governance/constitution.md).
