---
name: vibey-architecture
description: Onion layers for vibey (domain, application, infrastructure, cli, tui), import-linter, where new code belongs, the one-package layout, and how to file a sub-doctrine. Use before adding a module under src/ or writing a standing rule.
allowed-tools: Read Grep Glob Bash(lint-imports)
---

# vibey architecture

Dependencies point inward. `import-linter` enforces this in CI through contracts that are
**generated** from `[tool.vibey.layout]` in `pyproject.toml` (`python scripts/importlinter_contracts.py
render` rewrites `.importlinter`; `check` fails on drift). The tree is one package
(ADR-0115): `src/vibey/<layer>/<context>/<folder>/<module>.py`.

The contracts, by the names `.importlinter` gives them: `Onion architecture layering`; `domain
imports stdlib and itself`; `application and tui import no ORM and no database driver`; `asyncpg is
imported only where the layout says`; `nothing inward of cli and tui imports the composition root`;
one `<context> imports another context only along a declared edge` per context; `Interfaces declare
seams, never consume them`; and `models and contracts import no repositories or controllers`.

```
src/vibey/
├── domain/            # PURE. stdlib and vibey.domain only. No I/O, no async, no clock.
├── application/       # Protocol ports + use cases. Imports domain + stdlib.
├── infrastructure/    # Adapters: SQLAlchemy, database drivers, httpx, aio-pika, SDKs.
├── cli/               # Typer. Calls application via bootstrap.
├── tui/               # Textual. Calls application via bootstrap. (outside the coverage floor)
├── capabilities/ jsonrpc/ mcp/   # the runners' shared protocol layers (context `runners`)
└── bootstrap/         # Composition roots, one class each -- the layer that sees every other.
```

The contexts are `engine` (the conductor), `claudeloop`, `codexloop`, `qwenloop`, `runners`, `gh`,
`bootstrap` and `skills`; which may import which is the edge table
`[tool.vibey.layout.context_imports]`. Inside a context the folder vocabulary is closed
(ADR-0118): `models/` and `contracts/` are shells, `services/`, `repositories/` and `controllers/`
are behaviour, and an `interfaces/` folder sits beside each.

## Where does new code go?

1. **Touches FS, network, clock, database, or an SDK?** -> `infrastructure/<context>/`, behind a
   `Protocol` in the `interfaces/` folder beside the port's services
   (`application/<context>/services/interfaces/` for the application's ports). Persistence goes
   through `PostgresOrmInterface` (`infrastructure/engine/repositories/`), SQLAlchemy 2 async over
   asyncpg (ADR-0136, proposed). Never `import asyncpg` or vendor SDKs elsewhere: the modules
   allowed the driver are listed in `[tool.vibey.layout.driver]`, a list that only shrinks, and
   `tests/meta/test_raw_sql_budget.py` fails when the raw SQL in a file differs from
   `tests/meta/raw_sql_budget.json`.
2. **Pure decision, zero I/O?** -> `domain/<context>/`. Examples: `phase`, `rotation`, `noloss`,
   `circuit`, `effort`.
3. **Orchestration (port -> domain -> port)?** -> `application/<context>/`.
4. **Argument parsing / terminal formatting?** -> `cli/<context>/controllers/` or `tui/`.
5. **Wiring concrete implementations to Protocols?** -> `bootstrap/` ONLY.

When in doubt, push logic inward. `lint-imports` names the broken contract when you violate the onion.

## Queues, lanes and measurements

- **Jobs** go through the job repository port (`job_repository_interface.py`), never to a backend
  directly (ADR-0044). PostgreSQL is always the record. `[queue] backend` (or
  `VIBEY_QUEUE_BACKEND`) selects what dispatches: `postgres` is the default in code today,
  `rabbitmq` is selectable, and ADR-0044 names RabbitMQ as the intended default. A handler never
  assumes which one it runs on.
- **Engine runs** go to a loop's queue: two loops, one instance per model (8.c). See the
  `vibey-engine-adapters` skill.
- **Test runs** go to the one test harness per machine (8.e): `vibey test run`. Never start a
  second pytest beside a running one. See the `vibey-testing` skill.
- **Surface operations** (tracker, docs, secrets, files, email, SMS, messaging, configuration,
  cache, blob storage, security events) go through the surface's port
  (`*_port_interface.py`); each surface is driven by one lane on the bus (8.f, ADR-0133,
  proposed; `queue` is the default transport and needs `VIBEY_BUS_AMQP_URL`,
  `VIBEY_SURFACES_TRANSPORT=direct` opts out).
- **Every new loop, lane, queue, surface or test run records its measurements** through
  `MeasurementPortInterface` in the same change (8.g, ADR-0128). Unmeasured is incomplete.
- **Every application port is entered in `tests/fakes/registry.py`**, with its in-memory fake;
  `tests/fakes/test_port_parity.py` fails on a new port that is not.

## Shape: classes, behind interfaces

Code lives in **class objects** (ADR-0117, sub-doctrine 9.b). `python scripts/source_shape.py`
reports every violation and is silent when the tree is clean:

- **One top-level class per file**, the file named for it:
  `services/github_service.py` defines `GithubService`.
- **Every behaving class subclasses the Protocol beside it**, `GithubServiceInterface` in
  `services/interfaces/github_service_interface.py`. Only a **shell** -- a model or contract with
  fields and (de)serialisers, no behaviour, living in `models/` or `contracts/` -- has no interface.
- **No module-level function or statement.** A console-script target is a class method
  (`vibey.cli.engine.controllers.main:Main.run`).
- **Every `__init__.py` is empty** (the provenance header is a comment). No `__all__` façade.
- Interfaces **declare**; they never consume: an interface module imports the standard library and
  other interfaces only.

Why: a class behind an interface is substituted at its seam. The caller takes the interface, the
test passes a double, and nothing is patched, so the test depends on the contract rather than on
the import graph. With a 100% branch floor that is not a style preference: a branch reachable only
by `monkeypatch.setattr` is a branch whose test breaks for reasons unrelated to its subject.
`domain/` gets no exemption: a pure function is a method on a stateless class, and purity is
preserved. A parameter that names a behaving class is typed `Any` at the interface, which keeps the
interface from importing its consumer.

See ADR-0117 and ADR-0118; sub-doctrines 9.b, 9.k and 9.l.

## Dogfood the family first

If a capability exists inside this family, use it. Do not reimplement it, and do
not reach for a third-party equivalent. The bar is not "is ours better" — it is
"does ours do this at all".

Between `vibey.infrastructure.bootstrap`'s retry and a retry loop, use theirs. Between its
dead-letter routing and a hand-rolled failure path, use its. Between its
correlation scope and threading a request id by hand, use its. When the choice is
between using a family feature and not using it, **always prefer using it**.

The shape is the one this codebase already uses: a Protocol in
an `interfaces/` folder, an adapter in `infrastructure/` that satisfies it with
the family capability, and a line in the `bootstrap/` layer. Dogfooding is not a new pattern
here — it is the existing one, applied to ourselves.

A new implementation of something the family already ships needs a written reason
at the call site, and the reason must be a capability gap. If ours is missing
something, the fix is to add it to ours.

See ADR-0017 (and sub-doctrine 10.e) for the parity backlog.

## One package, nine layers, eight contexts

The former tenants are contexts of the one `vibey` package (ADR-0115): claudeloop, codexloop and
qwenloop (two engines, `gptossloop` and `qwenloop`) are the `claudeloop`, `codexloop` and `qwenloop`
contexts; vibey-runners-common is `runners` (`capabilities`, `jsonrpc` and `mcp` layers); vibey-gh is
`gh`; vibey-skills is `skills`; vibey-bootstrap is `bootstrap`. There is one `pyproject.toml` and no
uv workspace. Their former GitHub repositories and PyPI projects no longer exist -- never link
either; link the directory in this repository instead.

- **One set of gates.** Root ruff, `mypy --strict src/vibey`, `lint-imports`, bandit and the eight
  per-layer 100% coverage floors cover every context; CI's `python-compatibility` job runs the
  whole suite on Python 3.13 and 3.14 (see the `vibey-quality-gates` skill).
- **Tests mirror the tree** under `tests/<layer>/<context>/`; scripts, docs, agent guidance and every
  other meta file live at the root, once (ADR-0119, sub-doctrine 9.l).
- **A context imports another only along a declared edge** in the edge table; the generated
  contracts enforce it.

## Everything-as-code, and never less of it

If a thing can be declared in the repository and reconciled from it, that is how
it is done. Branch protection and the repository profile live in `.vibey-gh.toml`
(`[rulesets]`, `[repository_profile]`) and are reconciled by `vibey-gh`; pipelines
are rendered from templates; policy is `.importlinter` and the coverage gates. No
settings page, no one-off `gh api`, no runbook step that says "then set X".

And **everything that can be generic and configurable must be.** A hard-coded
value that could have been a key, a special case that could have been a rule, a
path that could have been discovered — each takes a decision away from whoever
adopts this next, silently. Never change anything to a state that is less generic
or less configurable. A default is fine; a default is configurability with an
opinion. A constant is not.

Worked example: `find_root` walked to `.git`, which broke the moment a project
lived inside a repository belonging to something else. The fix was not an
explicit root at the two call sites that noticed — it was that a directory
carrying its own `.vibey-gh.toml` stops the walk. Same work, aimed at the general
shape. See ADR-0018.

## Convergence-Driven Development is the delivery loop

Every change uses Specification-Driven Development (SDD) for intent and
acceptance criteria, Test-Driven Development (TDD) for executable checks, and
Convergence-Driven Development (CDD) above them to ground, implement, test,
review and repair against the actual tracked repository. At every iteration,
classify the trajectory as converging, neutral or diverging against the
remaining criteria and failing checks. A divergence is allowed only when it is
small, bounded and has a concrete path to reconvergence; large or pathless
divergence is abandoned. Never treat activity, a marker or a generated file as
completion evidence. See sub-doctrine 9.c and ADR-0039.
Project atoms can compose chemical structures, and a suite of suites can be
alive in the digital realm as a software organism when identity, feedback,
adaptation, repair and exchange are evidenced; inspect that higher-order
trajectory whenever the change participates in it.

## A standing rule goes in the canon

This project has law, not just decision records: the constitutional cluster in
`docs/gh/` — the Constitution, the Twelve Doctrines, the Ten
Commandments, the Bill of Rights, SD-01 — indexed by `vibey-gh corpus-index` so
drift between published law and its index is one hash comparison.

The Twelve are **sealed**. Anything new files as a **sub-doctrine** under one of
them, in the established form, and is ratified by the operator's merge (Article
II.3). The ratchet applies: a refinement may strengthen, never weaken.

So if what you are writing binds future decisions, survives a rewrite, and is
about conduct rather than mechanism — it is a sub-doctrine, and writing it only as
an ADR leaves it with no ratification, no ratchet protection and no chunk in the
corpus. Write both: the sub-doctrine states the rule, the ADR argues it.

"PostgreSQL, not SQLite" is a mechanism and stays an ADR. "Dogfood the family" is
a rule and belongs in the canon. See ADR-0020 and sub-doctrine 12.b.

### Filing a sub-doctrine

1. **Pick the parent.** Find the one of the twelve `## N — title` headings in
   `docs/governance/doctrines.md` the rule stands under. Use the next free
   letter (the headings and run-in entries in `docs/governance/doctrines.md` show the next free letter).
2. **Write it in the established form** — one bold run-in paragraph under the parent
   heading:

   ```
   **9.c — short title** *(ratified by the merge that carried this entry)*: the rule,
   stated as conduct, in present tense.
   ```

   The ratification note becomes a date only after the fact; do not pre-date it.
3. **Write the ADR** that argues it and cite the sub-doctrine by number (ADR-0016
   through ADR-0020 pair with 9.b, 10.e, 12.c, 2.b and 12.b).
4. **Regenerate and check the corpus index** from the repository root:

   ```bash
   uv run vibey-gh corpus-index          # rewrites corpus-index.json
   uv run vibey-gh corpus-index --check  # "corpus intact: N chunk(s)"
   ```

   The index lives at `docs/governance/corpus-index.json` (33 chunks on
   2026-12-21); there is no root copy. Commit it with the doctrine change.
5. **Ratify by human merge.** Article II.3: the doctrines' sub-entries are ratified
   by humans through reviewed pull requests — a machine may draft, a human
   ratifies. Article IV.2 (the ratchet): a change may clarify, strengthen or
   extend; it may never weaken.
6. **Know the blast radius.** Article V.4: a ratified change to the canon yanks
   every prior release of the code. A sub-doctrine merge is a release-level event.

A standing subdoctrine carried verbatim in agent files (such as SD-01 in
`CLAUDE.md`) is amended only by the operator, with a version bump — never edited
in passing.

## The forbidden imports

`domain/` must never import:
- Any layer: `vibey.application`, `vibey.infrastructure`, `vibey.cli`, `vibey.tui`
- Third-party: `asyncpg`, `psycopg`, `httpx`, `typer`, `structlog`, `pydantic`, `textual`
- `vibey.bootstrap` and `vibey.infrastructure.bootstrap` — named rather than categorised: they carry the
  Azure SDK and OpenTelemetry, so importing them here pulls a third-party graph in transitively
- I/O, async and wall-clock from stdlib: `tests/domain/test_domain_purity.py` walks
  the AST and rejects imports of `asyncio`, `asyncpg`, `subprocess`, `socket` and
  `pathlib` (plus the third-party names above), calls to `open()`, `os.environ`,
  `os.getenv`, `datetime.now()`/`today()`, `time.time()`, and any `async def`,
  `await`, `async with` or `async for`

`domain/` imports the standard library and `vibey.domain` itself, nothing else (the third-party
names it may not import are `[tool.vibey.layout.domain] forbidden_external` in `pyproject.toml`).
The generated import contract bars `vibey.bootstrap` and `vibey.infrastructure.bootstrap` from it.

`application/` must never import:
- `vibey.infrastructure`, `vibey.cli`, `vibey.tui`

## Verify before committing

```bash
uv run lint-imports
```

If it fails, the error names the contract and the violating import. Fix it by
moving the offending code to a layer that can legally import the dependency,
or by abstracting the dependency behind a Protocol in an `interfaces/` folder
of the consuming context.

The onion layering's authority is `[tool.vibey.layout]` in `pyproject.toml` (the source of the
generated `.importlinter`) and `docs/plans/architecture-and-roadmap.md`. ADR-0115 to ADR-0119 govern
the tree, the class and interface shape, the folder vocabulary and what `src/` may hold.
