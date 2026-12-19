---
description: A walk-through for a small software team in a government's armed forces or civil agency that builds an equipment-readiness log on a model it hosts itself, with the network shut, scopes it can read, and a record an inspector can verify.
---

# The government and military demo: a readiness log, on a machine you control, with a record you can hand an inspector

> [!IMPORTANT]
> **Bottom Line Up Front (BLUF):** For a small software team inside a government, with its armed
> forces first, that wants an AI coding agent to build an internal tool without sending code or
> data to a company outside its control. You build a small equipment-readiness log on one host you
> own, on a local model that costs nothing per token, with web access shut. Afterwards you have
> the tool on a local branch and an append-only record of every decision. vibey holds no
> certification and claims none: it gives an assessor mechanisms to examine, and says plainly
> which controls stay with you. vibey is 0.4.0 and under active development.

Governments, with their militaries, are the fourth of the six audiences vibey names, and the
constitution places honouring governments directly after the standard above the standard, with
the armed forces of such a government standing exactly where it stands
([Article I.2](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey_tools/gh/docs/constitution.md);
[sub-doctrine 2.a](https://github.com/the-vibey-project/vibey/blob/develop/src/vibey_tools/gh/docs/doctrines.md);
[ADR-0087](../../architecture/decisions/0087-the-six-audiences-in-order.md)). Whether a government
qualifies is judged by that canon and its trust rules, not by this page. This page follows one
small, invented project from an empty machine to a finished build and a record you can hand to
someone else. The unit and the tool are illustrative: nothing here describes a real organisation,
adopter or result, and no real agency, force or contractor is named.

**What vibey is, in one breath.** An AI coding agent writes software from plain-English
requests. vibey manages those agents like a project manager: it asks you questions first, builds
without you, checks the work, and writes every step to a record that can only be added to.

## The lesson: the quartermaster's ledger

The depot's equipment cage had a clipboard on a nail, and the clipboard was always out of date.

**Captain Reyes:** I need a readiness log: what is serviceable, what is waiting on a part, who
signed it off. I will not paste any of that into someone else's cloud.

**Professor Feynman:** Think of a quartermaster. She asks what you need before she issues
anything, the stores run while you are away, every issue is written in a ledger nobody may
tear a page from, and nothing leaves the cage on her say-so alone.

**Captain Reyes:** And if the stores run out?

**Professor Feynman:** Then the job stops and asks you; it does not draw on a supplier you did
not name. The picture stops working at one place: a quartermaster's judgement is trained. A
local model is a capable apprentice, so a person still reads what matters.

## Before you start: the honest costs

- **One host you own and control.** A Mac with 24 GB of memory or more, or a graphics card with
  about 16 GB (recommended, not yet verified); a 16 GB Mac cannot run the model
  ([hardware](../../reference/system-requirements.md#hardware)). If your unit has no such
  machine, this demo is not yet for you.
- **About 12.1 GB to download once**, and about 20 GB of disk. In a network that cannot reach the
  public internet, that download and the install have to cross the boundary through whatever
  approved transfer path you have; vibey has no offline installer bundle today.
- **Someone comfortable in a terminal.** You type the commands below. vibey spares that person
  the babysitting; it does not replace them.
- **Software that is free but not costless.** The licence is MIT and local turns are priced at
  zero. The host, its accreditation, its patching and your people's time are not.

## 1. Set it up once

Install vibey, PostgreSQL and Ollama, and pull the model: steps 1 and 2 of
[run agents on your own hardware](../outcomes/run-agents-on-your-own-hardware.md#steps). Keep the
two database roles they describe, and require `scram-sha-256` on every connection
([ADR-0061](../../architecture/decisions/0061-every-postgresql-connection-authenticates-with-scram-sha-256.md)):
the record's protection depends on it.

```bash
curl -fsSL https://raw.githubusercontent.com/the-vibey-project/vibey/main/scripts/install.sh | sh
ollama pull hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE
export VIBEY_FEATURE_GPTOSSLOOP=1       # paid engines are the default; switch the local one on
vibey doctor --sovereign-fit            # measures whether the model fits this machine
```

## 2. Shut the doors, then start the project with a brake on it

Run the sovereign path with web access shut: one local engine, no paid engine, no SearXNG, no
Brave key, and `[web] allow_hosts = []` in `vibey.toml`
([what leaves the machine, and how to stop it](../outcomes/run-agents-on-your-own-hardware.md#what-leaves-the-machine-and-how-to-stop-it)).
With that in place, a design topic that has no notes file parks a question for you instead of
searching.

```bash
vibey new readiness-log --repo ~/src/readiness-log \
  --intake "A web page where a depot clerk records the serviceability of each item of equipment, with the date, the clerk's name and, if it is unserviceable, the part awaited. A supervisor sees every unserviceable item. Nothing is deleted; a correction is a new entry that supersedes the old one." \
  --max-cycle-dollars 5 --max-cycle-turns 200
```

The cap is a backstop. The first defence is the allow-list in step 4, which keeps paid agents out
altogether. The cap matters only if someone later allows one; then it parks the work and asks
before spending more ([cap what agents spend](../outcomes/cap-agent-spending.md)).

## 3. Give the interview your own material

When vibey plans the design, it researches three topics: `prior-art`, `libraries` and `api-docs`.
Your own notes come first. Put your equipment categories, your sign-off procedure and the rules
about who may see what into a folder as `prior-art.md`, `libraries.md` and `api-docs.md`, each
starting with a `source:` line. A topic with its file is never searched for.

```bash
export VIBEY_EVIDENCE_DIR=~/notes/readiness-log
vibey doctor --engine gptossloop --conformance --record
```

The second command records that the local engine passed its checks; vibey uses no engine until
that has happened. To hand every build run a file of its own, such as this quarter's equipment
list, use run inputs ([ADR-0104](../../architecture/decisions/0104-run-inputs-hash-addressed.md)):

```bash
vibey inputs add PROJECT_ID --file ~/notes/readiness-log/equipment.csv
vibey inputs list PROJECT_ID     # digest, kind, size and name; never the content
```

## 4. Build on the local model only, and give the machine the least authority

```bash
vibey worker --provider gptossloop --engines gptossloop
vibey gates        # in a second terminal: what is waiting for you
```

`vibey gates` prints each question with the exact `vibey answer` command that answers it. These
are your decisions: what the page must do, what it must never show. When the interview is
finished, accept the design yourself:

```bash
vibey design accept PROJECT_ID --no-visual
```

Building then runs without you. You can stop the worker at any time: work lives in a queue and
the database, and a restarted worker picks up where the last one stopped.

**Who may do what.** vibey separates the people and tools that drive it. The hub, which the
phone and editor clients talk to, listens on loopback by default; reaching it from another
machine needs both `--host` on the command line and `[hub] lan = true` in `vibey.toml`. A tool
that drives vibey for you, such as an editor or an LLM, holds only the scopes you grant. Pair it
with the least that works:

```bash
vibey hub start
vibey hub pair --scope view --scope answer     # may read status and answer questions; may not spend
```

A gate whose answer spends money needs the `spend` scope, which this pairing does not hold
([the hub's scopes](../../reference/hub-api.md#pairing)). Declaring paid use, changing caps and
the database connection are out of reach of every hub scope.

## 5. Review it, and stop short of deploying

When the build is done, vibey parks two questions in turn: your verdict on the result, then
whether to deploy at all.

```bash
vibey answer GATE_ID --verdict accept
vibey answer GATE_ID --choice local_only
```

`local_only` is a complete finish, and the work stays on a local integration branch. This demo
stops here on purpose: the deployment stages are not yet proven against real cloud accounts
([deploy without holding cloud secrets](../outcomes/deploy-without-storing-secrets.md)).

## 6. Hand someone the record

```bash
vibey doctor                                         # ledger-guard and db-passwordless must say PASS
vibey cost                                           # spend this cycle, per engine
vibey ledger show --limit 100                        # every decision and answer, in order
vibey ledger export PROJECT_ID -o ledger.jsonl       # a shard with its hash-chain head
```

On the all-local path `vibey cost` shows zero for every engine. Copy the exported shard off the
machine, so its head cannot be rewritten by whoever can rewrite the database
([keep a tamper-evident record](../outcomes/keep-a-tamper-evident-record.md#steps)). Every
ledger event names its engine and a provenance, and a person's command also records the
operating-system account. What the shard leaves out, and why, is in
[what gets published](../ledger-publication.md). The assessor's checklist, mechanism by
mechanism, is in [take vibey into a regulated environment](../outcomes/take-vibey-into-a-regulated-environment.md).

## Captain Reyes' teach-back

**Captain Reyes:** I installed vibey, PostgreSQL and the local model once, and shut web access. I
started the project with a plain description and a cap, gave the design interview our own
material, and ran a worker that can use only the local engine. I answered the questions that are
ours, accepted the review, finished locally, and exported the record for the inspector.

**Professor Feynman:** That is the whole walk. Remember the doors: without notes the design step
looks things up on the web unless you shut it, and a paired tool holds only the scopes you gave it.

## The evidence

| Claim | Where it is proved |
|---|---|
| The local engine runs on your hardware | [ADR-0064](../../architecture/decisions/0064-gptossloop-is-the-sovereign-engine.md) |
| The default model is the Heretic v2 build, 12.1 GB | [ADR-0099](../../architecture/decisions/0099-heretic-v2-of-gpt-oss-20b-is-the-sovereign-default-model.md) |
| `--engines` confines the worker, and local engines are chosen first | [ADR-0038](../../architecture/decisions/0038-local-engines-are-preferred-first.md) |
| A tripped cap parks a gate instead of spending | [ADR-0024](../../architecture/decisions/0024-every-bounded-ladder-parks-with-a-grant.md) |
| Your notes win, and web research is local-first | [ADR-0102](../../architecture/decisions/0102-local-first-search-and-a-provisioned-searxng.md) |
| The hub binds to loopback, and a client holds only granted scopes | [ADR-0068](../../architecture/decisions/0068-the-hub.md), [ADR-0071](../../architecture/decisions/0071-hub-pairing-and-trust.md) |
| The ledger refuses edits and is exported with a chain head | [ADR-0055](../../architecture/decisions/0055-the-ledger-is-append-only-by-the-database.md) |
| Every database connection authenticates with `scram-sha-256` | [ADR-0061](../../architecture/decisions/0061-every-postgresql-connection-authenticates-with-scram-sha-256.md) |
| Deployment needs your recorded consent | [ADR-0014](../../architecture/decisions/0014-optional-visual-design-and-deployment-opt-in.md) |
| Each job runs in an isolated worktree | [ADR-0008](../../architecture/decisions/0008-worktree-isolation.md) |

## Limits

- **This walk-through has not been recorded end to end.** The commands were checked against
  `vibey --help` at `develop` commit `6e4af1865` (vibey 0.4.0), and each step's claims come from
  the guides linked above. A single unbroken run on one machine is not on record, so the demo
  describes what you will see and shows no output it did not capture.
- **vibey holds no certification and claims no compliance.** It maps to no framework, and no
  authority to operate, accreditation or approval attaches to it. An assessor gets mechanisms to
  examine; the controls of the host, the network, the people and the facility stay with you.
- **Isolation here is a git worktree.** Each job runs in an ephemeral worktree on your host,
  which separates the work, not the machine. A `container` level exists for loop-engine sessions,
  with a read-only root, dropped capabilities and an egress allow-list
  ([the `[isolation]` table](../../reference/configuration.md#isolation)), but it has not been
  run against a real container daemon, and this demo does not use it. A `vm` level is accepted
  in configuration and has no runtime: the worker refuses to start a project that asks for it.
- **A local model is not a frontier model.** [The honest ceiling](../local-models-ollama.md#the-honest-ceiling)
  says what it can carry; expect to answer more questions and fix more by hand.
- **The reviewer is the builder.** With one local engine, the check of each finished item is
  done by the engine that wrote it, and vibey records that weaker independence
  ([ADR-0035](../../architecture/decisions/0035-independence-is-the-default-not-an-absolute.md)).
  Have a person read what matters before it is relied on.
- **The record is tamper-evident, not tamper-proof.** The database refuses edits, and an
  exported shard carries a hash-chain head. The export has no verify command yet, and a copy kept
  off the host is what makes the head trustworthy.
- **Air-gapped operation is not packaged.** Shutting web access stops vibey's own research
  traffic. The install, the model pull and updates are your transfer problem, and the app vibey
  builds, its hosting and what it stores are your responsibility.
- **No support, service or endorsement comes with this.** It is a free tool and a guide.

## When it goes wrong

| You see | It means | Do this |
|---|---|---|
| `vibey doctor` says the model "is not served" | The model is not pulled | `ollama pull hf.co/mradermacher/gpt-oss-20b-heretic-v2-GGUF:MXFP4_MOE` |
| A `research_evidence` question appears | A topic had no notes and no search answered | Add that topic's file, then answer the question |
| `vibey doctor` fails `ledger-guard` or `db-passwordless` | The database roles or authentication are not as described | Fix the roles in step 1, then run `vibey doctor` again |
| `cycle budget exhausted` | Someone allowed a paid engine and it hit the cap | Leave the gate unanswered to stop there, or raise the cap with `--raw '{"max_dollars": 25}'` |

## Where next

- [Run agents on your own hardware](../outcomes/run-agents-on-your-own-hardware.md) and
  [take vibey into a regulated environment](../outcomes/take-vibey-into-a-regulated-environment.md):
  the two guides this demo rests on.
- [The non-profit demo](non-profit.md): the same walk for a small mission-driven team.

## Say it in one line

A small team in a government's armed forces or civil agency can have AI agents build an internal
tool on a machine it controls, at no per-token cost, and hand an inspector a record of every
decision.

## Improve this demo

If a command here printed something different, or a link does not prove its sentence, that is a
good first contribution, and a recorded run of this walk-through would be a better one. This
page is
[`docs/guides/demos/government.md`](https://github.com/the-vibey-project/vibey/blob/develop/docs/guides/demos/government.md);
[your first hour](https://github.com/the-vibey-project/vibey/blob/develop/CONTRIBUTING.md#your-first-hour)
takes you from a fork to a pull request. Not ready to edit? [Open an issue](https://github.com/the-vibey-project/vibey/issues/new/choose)
saying which step and what you saw.
