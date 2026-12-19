# 0003 — One GraphQL walk in the vibey-gh transport, shared by every capability that reads GitHub's GraphQL API

**Status:** proposed — needs operator ratification · **Date:** 2026-12-19 ·
**Cites:** sub-doctrines 8.b (`src/vibey_tools/gh/docs/doctrines.md:165`, the sentence at `:216-217`), 8.g (`:402`), 9.b (`:506`), 10.e (`:584`), 10.f (`:586`), 12.c (`:648`); vibey ADR-0016 and ADR-0017; vibey-gh ADR 0001 and 0002 ·
**Issue:** [#822](https://github.com/the-vibey-project/vibey/issues/822), from #145 and #136

## Context

Four snapshot classes are excluded today for one reason: nothing reads GraphQL. `review-thread`, `discussion`, `project` and `pinned-issue` are each listed with the reason "exists only in the GraphQL API" (`src/vibey_tools/gh/vibey_gh/forge_snapshot.py:199`, `:209`, `:210`, `:227`; the same table is `src/vibey_tools/gh/docs/forge-snapshot.md:304`, `:314`, `:315`, `:332`). The GitHub reader that would capture them is `GithubForgeReader` (`forge_snapshot.py:295`).

The transport has no GraphQL answer. `GhTransport` offers `run`, `json`, `probe` and `survey` (`src/vibey_tools/gh/vibey_gh/gh_transport.py:58`, `:80`, `:92`, `:107`; class at `:34`), each "the extraction of a runner that exists today" (`:1-5`). Its interface is `GhTransportInterface` (`src/vibey_tools/gh/vibey_gh/interfaces/gh_transport_interface.py:27`, methods at `:37`, `:53`, `:68`, `:86`). The forge-neutral transport is narrower still: `executable` and `survey` (`interfaces/forge_transport_interface.py:26-42`), and the forge-neutral adapter's verbs (`interfaces/forge_adapter_interface.py:37-123`) name no GraphQL concept.

GraphQL is already walked by hand, once per capability:

- `Flattener._review_threads` (`src/vibey_tools/gh/vibey_gh/flatten.py:610`) builds its own query (`_THREADS_QUERY`, `:152`), sends every variable with `--raw-field` (`:660-666`, `:670`), reads the `errors` array (`:691-695`), distinguishes the two endings a page can have (`:733-742`) and bounds itself at `_THREAD_PAGES = 20` pages of `_THREADS_PER_PAGE = 100` (`:127-132`, `:655`).
- `github_state.upsert_comment` builds a mutation by hand (`src/vibey_tools/gh/vibey_gh/github_state.py:117-126`).

A third and fourth hand-walk, for Discussions and for Projects v2, is exactly what sub-doctrine 10.e forbids: the family's one implementation, never a second (`doctrines.md:584`). Flatten's own comments record the lessons a new walker would otherwise re-learn at the cost of a wrong answer: `--raw-field` and not `--field` for `String` variables (`flatten.py:660`), GraphQL answering HTTP 200 with the failure in `errors` (`:685-695`, where reading past it once turned a failed query into "there is no open pull request"), and `hasNextPage` true with a null `endCursor` being the walk giving up and not the walk finishing (`:631-636`, `:733-742`). The last is sub-doctrine 10.f in practice: a walk that stopped early is unknown, never complete (`doctrines.md:586`).

**A fact about flatten's walk that shapes this design.** It does not page a top-level connection. It asks for `pullRequests(first: 2)` and pages the `reviewThreads` connection *nested under the first pull request*, repeating the outer selection each page, and it carries rules a generic walk does not: a second pull request on the branch is named but not walked (`flatten.py:639-643`), a missing `pageInfo` is a problem (`:724-731`), and the `gh` repository is resolved once, on the first page (`:645-649`). Flatten's tests pin that behaviour.

**Where GraphQL belongs.** It is GitHub's dialect. Sub-doctrine 8.b says "nothing in vibey's core ever couples to a platform's native dialect; the protocol is vibey's, everywhere" (`doctrines.md:216-217`), and a declared GitHub relays through the sovereign Forgejo (`:227`). Per #145's open question 3, Forgejo has no GraphQL API and no Discussions. I did not check Forgejo's API surface myself; I take it from the issue.

## Options considered

**A. One `graphql` walk on the GitHub transport.** A method on `GhTransportInterface`, implemented once in `GhTransport`, extracted from flatten's walker the way the transport's other answers were extracted from the runners that preceded them. A capability passes a query, its variables and the path to one connection, and gets every node or a problem string. Consequences: one place holds the `--raw-field`, `errors` and null-cursor rules; each new capability is a query and a path; flatten has to move onto it, which is a change to a tested, load-bearing check (see Consequences).

**B. One walker per capability** (today's shape): flatten's, then discussions', then projects'. Consequences: each re-learns the three lessons above, probably in a different order of mistakes; the family holds four implementations of one idea (10.e); and a mistake fixed in one is silently alive in the others.

**C. `gh api graphql --paginate`.** `gh` pages only the top-level connection named by `$endCursor`; it cannot page a nested connection (a discussion's comments, a project's items), and it leaves `errors` handling and the "walk gave up" distinction to each caller. It removes the cursor loop and nothing else. It also hides the page bound, so a connection that never ends is not bounded by this code (12.c).

## Decision

**A.** The evidence is that every lesson the walk must carry is already written down in flatten and nowhere else, and that two more capabilities are queued behind it. GraphQL stays on the GitHub side: it is added to `GhTransportInterface`, not to `ForgeTransportInterface` or `ForgeAdapterInterface`, whose verbs are forge-neutral (8.b). The snapshot envelope stays neutral; only the payloads are GitHub's. A reader for another forge never sees the method.

## The shared walk

The contract, stated so a lane can build it and a reviewer can check it. The signature is an illustration, not a final spelling:

```python
def graphql(
    query: str,
    variables: Mapping[str, str],
    connection: Sequence[str | int],
    *,
    pages: int = DEFAULT_GRAPHQL_PAGES,
) -> tuple[list[dict[str, Any]], str]: ...
```

- `connection` is the key path from `data` to the connection. An integer element indexes a list, so flatten's `("repository", "pullRequests", "nodes", 0, "reviewThreads")` can be expressed without changing its query. The query must declare `$after: String` and select `pageInfo { hasNextPage endCursor }` and `nodes`.
- Every variable is sent with `--raw-field` (`flatten.py:660`).
- A non-empty `errors` array is a problem that names the first message (`flatten.py:691-695`). It is checked before `data` is read.
- `hasNextPage` true with a null or empty `endCursor` is a problem, not the end (`flatten.py:733-742`). A missing `pageInfo` is a problem too (`:724-731`).
- Reaching the page bound is a problem that names how many nodes were actually read, not `pages x page size` (`flatten.py:744-750`). The bound is a parameter with a declared default (12.c), not a constant in the walk.
- The result is the nodes read so far *and* the problem: a walk that stopped early still returns what it saw, as flatten's does, and the caller decides whether a known partial loss is enough to refuse (10.f).
- A nested connection that cannot be reached by an index path (a discussion's comments, a project's items) is walked by a second call per parent node, selected with `node(id:)`, the way the snapshot walks reviews and timelines one parent at a time.
- Tests use `ScriptedGhTransport`, never a patched import. That fake is specified in `docs/plans/qwenstorm-3.0.0/specs/fakes-tenant-gh-1.md:33` and **does not exist in the tree yet**; the first lane below adds support for the method to it, or lands after it.

## Discussions

Two snapshot classes, `discussion` and `discussion-comment`. Replies are comments of comments, a nested connection, so they take the per-parent walk. The read starts at `repository.discussions`, ordered by `updatedAt` so a resumed capture can stop at what it already holds; the category and the answer state stay in the payload. This is GitHub-only: any other reader answers "could not look" and never an empty list.

I wrote these field names from the GitHub GraphQL schema as I know it. I did not query it for this record; the first lane that writes the query owns checking them.

## Projects v2

Projects belong to a user or an organisation, not to a repository (`forge_snapshot.py:210`). The repository's linked projects come from `repository.projectsV2`, and their items and field values from each project node, one parent at a time.

Reading them needs the `read:project` token scope, which `gh auth login` does not grant by default. A token without it must produce a *named* "could not look", never an empty project list: the problem text names the scope, for example "reading Projects v2 needs the `read:project` token scope; `gh auth refresh -s read:project` adds it". An empty list would read as "this repository has no projects", which is the same wrong answer flatten's `errors` comment describes. The exact refresh command is unverified.

## Consequences

- **Flatten's walker moves onto the shared walk.** That is the largest cost, and the reason this is an ADR and not a lane. Its tests pin today's behaviour, so the move must be a refactor that leaves them green and may not change `_THREADS_QUERY`'s results. The behaviours that are *not* generic (naming a second pull request, resolving the repository once) stay in flatten, around the walk.
- **`review-thread` and `pinned-issue` become capturable**, because the reason they were excluded is removed.
- **Cost.** GraphQL is rate-limited by query cost, not request count. The cost of a capture is unmeasured; sub-doctrine 8.g (`doctrines.md:402`) says every lane is measured, so the lanes report it.
- **Security impact.** The new method runs `gh api graphql` with variables from the caller. Every variable goes through `--raw-field` as a value, never interpolated into the query text, which keeps a repository or branch name from becoming query syntax. The `read:project` scope is a read scope; it widens what the token can read and nothing it can change. The walk never sends a mutation.
- **`upsert_comment` is not moved.** It is a mutation, not a read, and this record decides the read path only.
- **Nothing sovereign is built.** GitHub's Discussions and Projects have no Forgejo counterpart here; see the open decision below.

## Lanes this unblocks

| Slug-to-be | Title | Scope | Size |
|---|---|---|---|
| `roadmap-145-gh-graphql-walk` | The `graphql` method on `GhTransportInterface`, implemented in `GhTransport`, with `ScriptedGhTransport` support | one source file, its interface, one test file | M |
| `roadmap-145-flatten-graphql-walk` | Flatten's review-thread walk moves onto the shared walk, tests unchanged | one source file, one test file | M |
| `roadmap-145-capture-discussions` | The `discussion` class in the GitHub snapshot reader | one source file, its interface, one test file | M |
| `roadmap-145-capture-discussion-comments` | The `discussion-comment` class, replies by the per-parent walk | one source file, one test file | M |
| `roadmap-145-capture-projects` | The `project` class, with the `read:project` problem text | one source file, one test file | M |
| `roadmap-136-capture-review-threads` | The `review-thread` class | one source file, one test file | S |
| `roadmap-136-capture-pinned-issues` | The `pinned-issue` class | one source file, one test file | S |

## Open decisions for the operator

Quoted from #145's open question 3, and **not answered here**:

> **Discussions and Projects** exist differently per forge. Forgejo has no Discussions.
> Should vibey provide a sovereign equivalent (for example Matrix rooms, 8.b messaging
> default), or treat Discussions as a GitHub-relay-only feature?

Whichever way it is answered, capture of GitHub's Discussions records what the declared relay holds. Nothing sovereign is built until the question is answered.

## Verification owed

- The walk against a live GitHub, under the opt-in `network` tier (`VIBEY_GH_NETWORK_TESTS=1`). I have not run any GraphQL query for this record.
- Flatten's behaviour unchanged after it moves onto the walk, including the second-pull-request naming and the null-cursor and missing-`pageInfo` endings.
- The `read:project` message on a token without the scope, and the exact refresh command it names.
- The discussion and project field names, against GitHub's schema.
- GraphQL rate-limit cost per capture, measured (8.g).
- Whether an index in `connection` is enough for flatten, or whether its nested walk needs the per-parent `node(id:)` form instead; this decides the size of `roadmap-145-flatten-graphql-walk`.
