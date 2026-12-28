# Okta Workflows

Helps you avoid silent errors and hard limits when you sync identities into Okta with Okta Workflows (Okta's low-code automation tool). The main case is a sync from a source of truth such as Entra ID.

**Use it when** you are building or debugging such a sync. It is a field reference of quirks, record caps and verified workarounds.

```text
/plugin install okta-workflows@vibey
```

## Before you rely on it

**Test each behaviour in your own org.** Okta Workflows is a continuously updated online service with no version numbers.

**Two items are speculative.** They are labelled **THEORY** and **UNCONFIRMED**.

**Know what it is.** It is not a general Okta Workflows tutorial. Every claim is tied to its source: Okta docs `.htm` pages, Okta support KB articles, `maxkatz.net` tips (Max Katz's "Workflows Tips" series) and release notes.

## Skills

There is one overview skill and one skill for each section of the field reference.

- **okta-workflows-field-guide**: the overview that cuts across everything.
  - The most important rule: **never do bulk or looping work synchronously in a parent flow**. Use Stream Matching Records, or For Each - Ignore Errors with bounded `concurrency`, into helper flows.
  - The summary (TL;DR) and five key findings.
  - Six recommendations: type conversion at design time, concurrency for bulk syncs, state across pages, Preview to Production promotion, guardrails and benchmarks, and Entra specifics.
  - Caveats: the THEORY and UNCONFIRMED labels, no latency SLA, and two concurrency figures that are easy to confuse.
  - Platform changes in **2025–2026**: the Okta ITP connector, the Send Slackbot Message deprecation, Connector Builder Polling Monitors, and OKTA-928020, OKTA-858112 and OKTA-946866.
- **okta-workflows-branching** (§1): the If/Else and If/ElseIf cards.
  - Comparisons do **no implicit type coercion**, so a wrong branch runs silently: `"6"` Text vs `30` Number, `"80" > "9"`.
  - Do not nest more than 3 If/ElseIf.
  - A tip-bug when passing a value into an If/ElseIf (use Flow Control - Assign).
  - Return and Continue If act as anonymous helper flows inside If/ElseIf and If Error blocks.
  - You cannot drag outputs from inside a branch to later cards (use Create Outputs).
  - If/Else takes only one condition (And, Or, Not or XNOR).
- **okta-workflows-loops** (§2): loops.
  - For Each - Ignore Errors (`asyncEach`) has a `concurrency` input that can flood the Okta connector ceiling: 30 concurrent, 15 GET per user, `core.concurrency.org.limit.violation`.
  - It "ignores errors" only from the parent's point of view.
  - Plain For Each returns no outputs, so use Map/Reduce or a shared Table or stash.
  - Deeply nested iteration cards trigger CPU-time throttling.
  - List - Filter has a starts-with trap.
- **okta-workflows-tables** (§3): the built-in data store.
  - Search Rows (`searchRows2`) is **case-sensitive** and has no "starts with".
  - It returns at most **3,500 rows** whatever Limit says, so page with Offset.
  - Hard limits: 500,000 rows, 64 columns, 16 KB per cell, and 200/100 tables.
  - Also: a Where Expression JSON quirk, a read-then-write race because there is no upsert (**THEORY**), and throttling on frequent requests.
- **okta-workflows-hooks-streaming** (§4): event hooks, streaming hooks and handler flows.
  - Streaming flows **cannot be stopped** and ignore deactivation (up to 1M records, about 13h per 500k and 25h per 1M).
  - The `Record`/`State` contract is rigid. `State` does not accumulate across pages.
  - The workaround is a do-while with Connector Builder Paginate `object`/`break`/`path` (5,000-iteration cap).
  - Event hooks have no ordering guarantee. Limits: 3s timeout, 400,000 per 24h, 25 hooks, 500 trigger flows, 100 events per payload, 100 inline hooks.
  - API endpoint connections drop at 60s or 120s. See API Connector Close, or Call Flow Async with Return Raw.
  - It also covers the `Caller` `root_wf_id`.
- **okta-workflows-connectors** (§5): the Okta and Azure AD / Microsoft Entra ID connectors.
  - Okta groups: Search Groups matches exact `eq` only (Custom Search Criteria allows `sw` and `ew`). It covers the APP_GROUP, OKTA_GROUP and BUILT_IN types, with an **UNCONFIRMED** filtering bug, and Search Group Rule keyword search.
  - Okta rate limits: 30, 15 and 6,000 per minute, with DynamicScale multipliers.
  - Entra sign-in: delegated permissions only, with no app-only access, so use a service account. A scope change breaks reauthorization.
  - Entra record caps: Search Groups 4,000, Search Group Members 900, Search Users 4,000. Member input takes no `#`.
  - Traps: mail-enabled security and distribution groups fail silently, List Contact Folder stops at 2 levels, and some search cards hard-code `domain`.
- **okta-workflows-execution-limits** (§6): resources and limits.
  - Run limits: 100 MB memory, 2,000,000 steps, recursion 250 ("Stack limit exceeded") and 10 invocations per second.
  - Data limits: a 1 MB "too large to display" payload, files of 10 MB or 2 GB (SFTP 25 MB).
  - Time limits: 30-day history and a 30-day pause.
  - Active flows by plan: 5, 50, 150 or unlimited (legacy ALM 100).
  - Automated flow throttling, and export flow rate limits (a 15-minute window: 10, 100, 300 or 1000).
- **okta-workflows-error-handling** (§7): errors and retries.
  - Card-level retry fires **only on 429** (and 504 in Connector Builder).
  - Custom retry status codes need a List Construct card and the "Specified errors" Raw Request dialog.
  - Nest no more than 3 If Error blocks.
  - For errors from helper flows, put Return Error or Return Error If outside the block.
- **okta-workflows-deployment** (§8): versions, deployment and flopack (flow package) import and export.
  - Export strips **connections and table data**, keeping only the table schema.
  - Broken references must be remapped by hand on import.
  - Schema rules: valid JSON, a 50-character `name` matching the folder, `connectors.json` names, the `^[a-z0-9_]{2,50}$` folder pattern, and the `details` object.
  - Folders go at most 5 deep, and duplicating a folder does not copy table data.
