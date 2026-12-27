---
description: Six short guides, each answering one question people bring to AI coding agents, with the commands, the evidence behind every claim, and the limits.
---

# What do you want to do?

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** Six guides, one per question people bring to AI coding
> agents: code that must stay on your machine, a bill nobody can explain, an auditor asking what
> the agent did. Pick your question below; each guide answers in one sentence, then gives the
> commands, the evidence and the limits, in under five minutes. Notices go to the
> [Discord server](https://discord.gg/Qvu8aYnVS).

vibey is a free and open-source AI principal software engineer: a copilot for your Claude Code
or Codex session.

Need vibey first? One command installs it and its runners on macOS or Linux, fetching uv and
Python 3.12 if they are missing:

```bash
curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh
```

It does not set up PostgreSQL 14 or later, the database, Ollama or the model; `vibey doctor`,
which it runs last, lists what is still missing. [Install](../install.md) walks through the
rest, and [Downloads](../downloads.md) has the files. To drive vibey from
Claude Code, Codex, Cursor, VS Code, Claude Desktop, Gemini CLI (over MCP) or Zed (over ACP),
see `vibey connect` in the [ACP guide](../acp.md).

## Where to start

Start from the problem, not the tool: read the one guide whose question is yours, run its
commands, and follow its links when you need to believe a claim. Each ends with what vibey does
not do, so read that before relying on it. The ledger and the gates turn up in every guide, so the
second one goes faster.

## Use it

- **[How do I run AI coding agents entirely on my own hardware?](run-agents-on-your-own-hardware.md)**
  Switch on the local `gptossloop` engine, on the Heretic v2 build of GPT-OSS 20B in Ollama,
  and allow no other; the queue, the ledger and the model stay on one machine, and web search can
  be shut off too.
- **[How do I cap what AI coding agents spend, and see where the money went?](cap-agent-spending.md)**
  Set a per-cycle dollar or turn cap with `vibey budget set`; the brake parks a gate when it
  trips, only the host or a device holding `spend` may say yes, and `vibey cost` shows each
  engine's spend.

## Run it for a team

- **[How do I keep a tamper-evident record of everything an AI agent did?](keep-a-tamper-evident-record.md)**
  Every decision, answer, handoff and cost goes into a PostgreSQL ledger the application
  cannot rewrite, and each export walks a SHA-256 chain over it.
- **[How do I review an AI-built change before it can merge?](review-ai-changes-before-merge.md)**
  A REVIEW gate waits for your verdict, vibey can open a draft pull request when you declare
  `[publish]`, and vibey-gh merges only on checks that passed on the exact head commit.
- **[Can an AI agent deploy my software without holding cloud secrets?](deploy-without-storing-secrets.md)**
  Partly, and not yet for production: the opt-in OpenStack or Azure stages keep no credential
  and change nothing until you consent, but no real-cloud run is proven yet.

## Assess it

- **[Can I use vibey in a regulated environment?](take-vibey-into-a-regulated-environment.md)**
  A checklist of the mechanisms an assessor asks about, each with its evidence, including the
  hub's scopes and the release attestations, and a plain list of what vibey does not provide.
  It is not a certification.

## Your question is not here?

Ask it in [Discussions](https://github.com/the-vibey-project/vibey/discussions). A
question two people ask is a guide worth writing, and writing one is a good first
contribution: copy the shape of any page above, and follow
[your first hour](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md#your-first-hour)
from a fork to a pull request. [ADR-0077](../../architecture/decisions/0077-outcome-guides-answer-the-questions-users-search-for.md)
says what every guide must contain.

## Where next

- [The non-profit demo](../demos/non-profit.md): the first two guides used together, on one
  small project.
- [How vibey survives a crashed agent](../../case-studies/how-vibey-survives-a-crashed-agent.md):
  why the queue and ledger behind every guide lose no work.

## Say it in one line

vibey's outcome guides answer one real question each, in under five minutes, with the commands, the evidence and the limits.
