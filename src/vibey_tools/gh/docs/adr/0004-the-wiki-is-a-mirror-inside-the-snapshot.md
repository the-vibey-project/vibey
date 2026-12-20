# 0004 — The wiki is captured as a mirror of its own git repository inside the snapshot, and verified with it

**Status:** proposed — needs operator ratification · **Date:** 2026-12-19 ·
**Cites:** sub-doctrines 7.c (`src/vibey_tools/gh/docs/doctrines.md:84`), 8.b (`:165`, the documentation default at `:187-189`), 8.h (`:412`), 10.f (`:586`), 12.c (`:648`); vibey ADR-0016 (`docs/architecture/decisions/0016-classes-behind-interfaces.md`) ·
**Related:** vibey-gh ADR 0003 · **Issue:** [#823](https://github.com/the-vibey-project/vibey/issues/823), from #145 and #136

## Context

The wiki is the one forge class the snapshot leaves out because it is a repository of its own: `("wiki", "The wiki is a git repository of its own.")` (`src/vibey_tools/gh/vibey_gh/forge_snapshot.py:216`; the docs row, `src/vibey_tools/gh/docs/forge-snapshot.md:321`, says it is "kept by cloning it"). The same reasoning excludes git objects, whose "lossless snapshot" is `git clone --mirror` (`forge_snapshot.py:215`, `forge-snapshot.md:320`). Sub-doctrine 7.c says what the ledger does not hold is a gap to be closed, not a saving (`doctrines.md:84-89`), so an excluded wiki is a standing gap and not a decision.

Facts about the code today, all read at this commit:

- **No git seam exists.** `src/vibey_tools/gh` has no `GitRunnerInterface` or `ScriptedGitRunner`; both are specified in `docs/plans/qwenstorm-3.0.0/specs/fakes-tenant-gh-1.md:26`, `:38` and not built. The package's dependencies are empty (`src/vibey_tools/gh/pyproject.toml:31`), and a git runner adds none: it shells out to `git`.
- **The repository object is not read.** `repository-metadata` is still excluded, "The repository object and its settings are not read." (`forge_snapshot.py:213`). Nothing in `vibey_gh` handles a `clone_url`.
- **The store verifies without the forge.** `JsonlSnapshotStore.verify` (`forge_snapshot.py:690`) walks the manifest and each class file and returns `tuple[Break, ...]` (`interfaces/forge_snapshot_interface.py:111`, `:185`; per-class checks at `forge_snapshot.py:733`); `vibey-gh forge-snapshot --verify DIR` "reads nothing from the forge: no network, no `gh`, no credentials" (`forge-snapshot.md:366-377`). A `Break` carries a class, a line, a `kind` drawn from `BREAK_KINDS` (`forge_snapshot.py:254`) and a sentence (`forge-snapshot.md:383-392`). The issue names the verdict type `ChainVerdict`; the code calls it `Break`, and this record uses the code's name.
- **The manifest already has the words this needs.** A class is `captured`, `could-not-look` or `not-selected`; `captured` with `observed: 0` "is a different fact from `could-not-look`" (`forge-snapshot.md:155-156`, `:281-284`).
- **Point in time** is the latest record at or before the moment (`forge-snapshot.md:201-203`).
- **`has_wiki` defaults to false** in the declared profile (`src/vibey_tools/gh/vibey_gh/config.py:2669`), is one of the flags the profile manages (`config.py:2700`), is loaded with the same default (`config.py:4342`) and is reconciled into the forge: `settings()` returns every flag in `FLAGS` with its current value (`config.py:2717-2723`), and the installer sends them (`src/vibey_tools/gh/vibey_gh/install.py:552-554`). This repository's root `[repository_profile]` (`.vibey-gh.toml:170`) does not set it; vibey-gh's own sets `has_wiki = false` (`src/vibey_tools/gh/.vibey-gh.toml:133`).
- **The snapshot has no redaction step.** Nothing in `forge_snapshot.py` redacts a payload. Sub-doctrine 7.c's one boundary is that secrets, credentials and people's private details are redacted where they would appear, and the redaction is recorded (`doctrines.md:90-92`).

## Options considered

**A. A mirror of `<repo>.wiki.git` in `<DIR>/wiki.git`, plus a `wiki` class whose records hold the mirror's refs.** The snapshot's chain, manifest and `--verify` cover it like any class, and git's own history is the wiki's history, so the capture is lossless. Consequences: a new git call on the host; the mirror is a directory of git objects beside the `.jsonl` files; and it cannot be redacted (see Consequences).

**B. Read pages through a forge API.** To my knowledge GitHub offers no REST or GraphQL API for wiki pages, and Forgejo does; I did not check either here. A page API loses history by construction and diverges per forge, which the neutral envelope exists to prevent.

**C. Keep the exclusion.** Cheapest, and the gap stays. 7.c names it a gap to close.

## Decision

**A.** Nothing I read contradicts it. It is the same answer the table already gives for git objects (`forge_snapshot.py:215`), applied to the wiki's own repository, and the manifest, chain and `--verify` already have the shape it needs. The part that is not free is redaction; I record it under Consequences and leave the choice to the operator.

## The mirror

- **The URL is derived, never configured.** It comes from the captured repository object: its `clone_url` with the trailing `.git` replaced by `.wiki.git`. Typing a wiki URL into configuration would be a second source of truth about where the wiki is (12.c). Because the repository object is not captured yet (`forge_snapshot.py:213`), the first capture lane depends on the one that captures it.
- **First capture:** `git clone --mirror <url> <DIR>/wiki.git`.
- **Later captures:** `git -C <DIR>/wiki.git fetch --no-prune <url> "+refs/*:refs/*"`. `--no-prune` is the point: a ref the forge deletes, or a force-push that rewrites a branch, does not make the old commits unreachable here, so the snapshot never loses a commit it once held. The forced-update refspec moves the local refs to the forge's, and the old objects stay in the object store.
- **Through `GitRunnerInterface`.** Git runs behind the interface `fakes-tenant-gh-1` specifies (`docs/plans/qwenstorm-3.0.0/specs/fakes-tenant-gh-1.md:26`), never `subprocess` inline (ADR-0016). The default tests use `ScriptedGitRunner` and a local bare repository.
- **Credentials.** They come from the user's `gh auth git-credential` helper, passed as a one-run `credential.helper` setting, so the URL stored in the mirror's configuration carries no token. Whether a wiki clone can authenticate that way for every forge is unverified.
- **Dependencies.** None added (`pyproject.toml:31`); `git` is the only requirement.
- **Both default operating systems (8.h, `doctrines.md:412`).** These commands behave the same under `git` on Arch Linux (`pacman -S git`) and macOS (the command line tools or Homebrew). I have run neither. One opt-in `network`-tier test (`VIBEY_GH_NETWORK_TESTS=1`) clones a real wiki on both.

## The has_wiki default

**Keep `RepositoryProfileConfig.has_wiki = False`** (`src/vibey_tools/gh/vibey_gh/config.py:2669`). Sub-doctrine 8.b makes self-hosted BookStack and the codebase's own docs the documentation surfaces, "never to a hosted or paid wiki" (`doctrines.md:187-189`), and the profile is reconciled into the forge (`install.py:552-554`), so a `True` default would switch wikis on in every adopter's repository on the next reconcile. That is the reason to keep it, and it is a reason about what the setting *does*, not about capture.

Capture never reads the declared profile. It reads the forge's own answer: the `has_wiki` field of the captured `repository-metadata` record. The declared value says what vibey wants; the forge says what exists.

## The manifest and verify

- **The `wiki` class** records `{"refs": {<ref>: <sha>, ...}}` with native id `refs`, one record whenever the mirror's refs changed, through the same chain as every class (`forge_snapshot.py:471`, `:475`). The point-in-time rule (`forge-snapshot.md:201-203`) then works unchanged: the refs record at or before a moment names the commits to read.
- **Manifest entry.** `captured` when the fetch succeeded, `could-not-look` with the problem word for word when it failed, and, when the forge's own `has_wiki` is false, `captured` with `observed: 0` and no git call at all: the forge's answer that there is no wiki, never an assumption (`forge-snapshot.md:155-156`).
- **`--verify` adds one check for `wiki.git`**, offline like the rest. Every sha in the latest refs record must exist in the mirror (`git cat-file -e`), and `git fsck --no-dangling` must pass. A failure is a `Break` (`interfaces/forge_snapshot_interface.py:111`) with `forge_class` `wiki`, a new kind added to `BREAK_KINDS` (`forge_snapshot.py:254`) and a docs row beside the others (`forge-snapshot.md:383-392`), and a detail sentence that names the missing sha or the `fsck` output. `--verify` still needs no network, no `gh` and no credentials.
- **A wiki that was never edited.** I believe GitHub creates `<repo>.wiki.git` only when the first page is saved, so a repository with `has_wiki` true and no pages may answer a clone with "not found". That must not be recorded as a permanent `could-not-look` nor as an empty `captured`; the lane decides which, and says so. I have not checked this against a live forge.

## Consequences

- **A new class and a new directory.** `wiki.git` sits beside the `.jsonl` files and `--verify` has a second kind of thing to check. A directory the manifest does not name is today a break (`unlisted-file`, `forge-snapshot.md:390`), so the manifest has to name the mirror.
- **It cannot be redacted.** Redacting history would rewrite shas and break the refs record's seal, which is the argument against redacting a sealed record in vibey's ledger design. Sub-doctrine 7.c says secrets, credentials and people's private details are redacted where they would appear, and the redaction is recorded (`doctrines.md:90-92`). A lossless mirror holds whatever any wiki revision ever held, including a secret someone committed to it. The snapshot has no redaction step today, so it is not a new violation, but this class is the first whose content cannot be given one. See the open decisions.
- **Never published.** The mirror stays in the snapshot directory. Nothing in this record adds it to a published shard.
- **Security impact.** The capture runs `git` with a URL derived from forge data. The URL is passed as an argument, never interpolated into a shell string, and the remote's host is the captured repository's own. A hostile wiki can contain hooks; they are not run, because a mirror clone has no working tree and the fetch runs no checkout. `fsck` runs over objects only.
- **Forgejo.** Its wiki URL follows a different shape and belongs to the Forgejo gaps lane, not this one.

## Lanes this unblocks

| Slug-to-be | Title | Scope | Size |
|---|---|---|---|
| `roadmap-145-capture-wiki` | The `wiki` class and the mirror through `GitRunnerInterface`; depends on `fakes-tenant-gh-1` and on `roadmap-136-capture-repo-metadata` | one source file, its interface, one test file | M |
| `roadmap-145-verify-wiki` | The `wiki.git` check in `--verify`: refs exist, `fsck` passes, a new `Break` kind and its docs row | one source file, one test file | M |
| `roadmap-145-wiki-network-proof` | The opt-in `network`-tier test that clones a real wiki, on Arch Linux and macOS | one test file | S |
| `roadmap-145-wiki-forgejo` | Forgejo's wiki URL, a later row and not a lane here | one source file, one test file | S |

## Open decisions for the operator

Quoted from #136's open question 3, because a wiki is people's text too, and **not answered here**:

> **Public or private?** Captured comments include people's text. The public ledger shard
> (7.a) needs a policy for what is published versus kept in a private tier.

Until it is answered, the mirror is held in the snapshot directory and is not published anywhere.

A second decision this record surfaces and does not make: **how 7.c's redaction boundary applies to a lossless mirror.** The choices I can see are to accept the mirror as unredacted and private, to refuse the class until redaction has a design, or to capture only the current tree. Each trades completeness against the boundary, and the choice is the operator's.

## Verification owed

- A mirror fetch after a force-push on the forge keeps the old commit reachable in the mirror.
- `--verify` catches a deleted object and a failed `fsck`, offline.
- The `has_wiki: false` path makes no git call at all.
- The never-edited-wiki case, against a live forge, and what the clone answers.
- That the mirror's configuration carries no token.
- The network proof on both Arch Linux and macOS (8.h). I have run no git command for this record.
