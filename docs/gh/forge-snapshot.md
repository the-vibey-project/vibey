# Forge snapshot

A repository's code is in git, and git travels: clone it anywhere and nothing is lost. The
rest of a project does not travel like that. Its issues, its pull requests and the reviews on
them, its labels, milestones and releases live in the forge's database, and leave only on the
forge's terms. `vibey-gh forge-snapshot` reads that state out of GitHub and writes it to plain
files the project owns.

This page is the reference for what those files contain. It is written so that someone who
has never seen this tool, holding only the files, could read them.

## What a snapshot is, and is not

A snapshot is a directory of [JSON Lines](https://jsonlines.org/) files, one per kind of
artifact, plus a `manifest.json` that says what happened to every kind. Every line is one
**record**: a small, forge-neutral envelope wrapped around the forge's own JSON for one
artifact, exactly as the forge returned it.

It is the first slice of [vibey#136](https://github.com/the-vibey-project/vibey/issues/136),
and it is deliberately narrow:

- **Read-only.** It never writes to the forge. Every call is a `GET` listing.
- **GitHub by default, any adapted forge on request.** `--forge` reads another forge through its adapter, into the same envelope (see [one envelope](#one-envelope-on-every-forge)).
- **Files only, from this command.** `vibey ledger forge-capture` writes the same records into
  the vibey ledger instead (vibey#1573, ADR-0112).
- **Native payloads.** Only the envelope is neutral. A payload is never translated, so no
  meaning is lost to a mapping a later slice might want to draw differently.

## Taking one

```bash
vibey-gh forge-snapshot --out forge-state
```

| Option | Meaning |
|---|---|
| `--out DIR` | Required. The snapshot directory. Created when missing; appended to when not. |
| `--forge KIND` | The forge to read: `github` (the default), `forgejo`, `gitlab` or `bitbucket`. A forge other than GitHub is read through the adapter `[platform]` selects for it, and needs `--repo` or `[platform] repository`, because `gh` cannot say which repository. |
| `--repo OWNER/NAME` | The repository. Without it, `$GH_REPO`, then the repository `gh` finds in the current directory. |
| `--classes a,b,c` | Only these artifact classes (the names in [the table below](#the-files)). Without it, all of them. |
| `--since MOMENT` | Capture from an ISO 8601 moment (`2026-09-18`, `2026-09-18T12:00:00Z`) rather than from the beginning. A moment with no offset is read as UTC. `--since resume` uses the resume point the last manifest recorded. |
| `--per-page N` | Items per listing page, 1 to 100. Default 100, GitHub's maximum. |
| `--clock-skew SECONDS` | How far this machine's clock may run ahead of the forge's. Default 300. See [resuming](#resuming-and-why-a-rerun-is-safe). |

It needs the [GitHub CLI](https://cli.github.com/) at version 2.48 or later (for
`gh api --paginate --slurp`), authenticated with read access to the repository. Draft
releases are only listed to an account with push access; without it they are simply not
returned.

The exit status is `0` when every selected class was captured, `1` when at least one could
not be looked at (the others are still written, and the manifest says which), and `2` when
the arguments name no capture at all: an unknown class, an empty selection, a moment that is
not one, a page size out of range, a negative clock allowance, or a repository that is not
`owner/name`.

**What it costs.** One API call per listing page, and one per change request for its
reviews, because GitHub lists reviews one pull request at a time. Measured on this
repository on 2026-09-18: a full capture took two minutes and held 264 entries from the
issue listing (pull requests' issue sides among them), 219 pull requests, 152 reviews, 335
review comments, 87 comments, 18 labels, 11 releases and 11 tags. Resuming from its cursor a
few minutes later took under five seconds.

## Resuming, and why a rerun is safe

Every class that can be bounded by a moment keeps a **cursor** in the manifest: the moment a
later capture of it can start from without missing anything. After a walk that covered
everything since the previous cursor, the cursor moves to the latest of three moments:

- the previous cursor;
- the latest update time the forge reported among what it walked, in the forge's own clock;
- the moment the capture began, by this machine's clock, set back by `--clock-skew` (five
  minutes by default) in case that clock runs ahead of the forge's.

The third is what lets a class with nothing in it, or nothing new, be resumed at all.
Without it, a repository with no review comments would never have a resume point. The
allowance costs nothing but calls: whatever it makes a later capture read again is counted
as unchanged. A machine whose clock runs further ahead of the forge's than the allowance can
carry a cursor past an update the forge has not reported yet, so the allowance is yours to
widen, and is recorded in the manifest.

A walk that met something unfinished (a workflow run still in progress) holds the cursor at
that run's creation, so a later resume reads how it ended. A hold only pulls a cursor back.

A walk that started *later* than the cursor, with `--since` past it or with any `--since` on
a class that has no cursor yet, left a stretch of history unwalked. Its cursor stays where it
was, so that the next resume starts at the gap and fills it instead of stepping over it.

The manifest's `resume_since` is the earliest of the cursors, and is `null` until every
resumable class has one:

```bash
vibey-gh forge-snapshot --out forge-state --since resume
```

A resumed capture appends to the same files and **continues the same chains**: the first
record it writes links to the last one already there. Three things make that safe to repeat:

- **Nothing identical is written twice.** Before writing, the store compares each artifact's
  content digest with the latest record it holds for that artifact. A match is counted as
  `unchanged` and not written. Rerunning a capture over a moment it has already covered
  appends nothing.
- **The cursor is inclusive.** GitHub's `since` means "updated at or after", so the artifacts
  updated at exactly the cursor are fetched again, and then counted as unchanged.
- **A class that could not be looked at does not move.** Its file is untouched and its cursor
  stays where it was, so the next resume covers the gap.

How each class is bounded by a moment:

- **Issues, comments and review comments** are filtered by GitHub itself (`since=`).
- **Change requests** cannot be: GitHub's pull-request listing has no `since`. They are paged
  by hand, most recently updated first, and the walk stops at the first one older than the
  moment instead of fetching every page to throw most away.
- **Reviews** have no update time of their own. Submitting, editing or dismissing a review
  updates its pull request, so a capture from a moment lists the reviews of every change
  request updated since then.
- **Labels, milestones, releases and tags** are small, have no such filter, and are walked
  whole every time. The unchanged check keeps that from costing any records.

Two honest limits:

- **A capture is not a transaction.** GitHub's listings are paged by position. If the forge
  changes while a capture walks it, an item can shift from a page not yet read onto one
  already read, and be missed by that capture. An item that is *updated* is always caught by
  the next resume, because its new update time is past the cursor; one that merely *shifted*
  is not. A periodic full capture (no `--since`) catches those, and costs only the records
  that actually changed.
- **Deletion is invisible.** A deleted artifact is never returned again. Nothing is written
  for it, and nothing here infers anything from its absence.

## The files

| File | Class | GitHub's name for it | Listed from | Native id | Resumable |
|---|---|---|---|---|---|
| `issue.jsonl` | `issue` | `issue` | `/repos/{repo}/issues?state=all` | `id` | yes |
| `comment.jsonl` | `comment` | `issue_comment` | `/repos/{repo}/issues/comments` | `id` | yes |
| `change-request.jsonl` | `change-request` | `pull_request` | `/repos/{repo}/pulls?state=all` | `id` | yes |
| `review.jsonl` | `review` | `pull_request_review` | `/repos/{repo}/pulls/{number}/reviews` | `id` | yes |
| `review-comment.jsonl` | `review-comment` | `pull_request_review_comment` | `/repos/{repo}/pulls/comments` | `id` | yes |
| `label.jsonl` | `label` | `label` | `/repos/{repo}/labels` | `id` | no |
| `milestone.jsonl` | `milestone` | `milestone` | `/repos/{repo}/milestones?state=all` | `id` | no |
| `release.jsonl` | `release` | `release` | `/repos/{repo}/releases` | `id` | no |
| `tag.jsonl` | `tag` | `tag` | `/repos/{repo}/tags` | `name` | no |
| `repository-metadata.jsonl` | `repository-metadata` | `repository` | `/repos/{repo}` | `id` | no |
| `commit-comment.jsonl` | `commit-comment` | `commit_comment` | `/repos/{repo}/comments` | `id` | no |
| `check-run.jsonl` | `check-run` | `check_run` | `/repos/{repo}/commits/{sha}/check-runs?filter=all`, for each captured change request's head | `id` | yes |
| `commit-status.jsonl` | `commit-status` | `status` | `/repos/{repo}/commits/{sha}/statuses`, for each captured change request's head | `id` | yes |
| `timeline-event.jsonl` | `timeline-event` | `timeline_event` | `/repos/{repo}/issues/{number}/timeline`, for each captured issue | `{number}/{event}/{id}`, or its `sha`, or its content digest | yes |
| `traffic.jsonl` | `traffic` | `traffic` | `/repos/{repo}/traffic/views`, `/clones`, `/popular/referrers`, `/popular/paths` | `views`, `clones`, `referrer:{referrer}`, `path:{path}` | no |
| `workflow-run.jsonl` | `workflow-run` | `workflow_run` | `/repos/{repo}/actions/runs`, from a moment by `created`; a run still in progress holds the resume point at its creation | `id` | yes |
| `ruleset.jsonl` | `ruleset` | `repository_ruleset` | `/repos/{repo}/rulesets?includes_parents=true`, then each ruleset in full | `id` | no |
| `branch-protection.jsonl` | `branch-protection` | `branch_protection` | `/repos/{repo}/branches?protected=true`, then each branch's `/protection`; a branch GitHub says has no classic protection adds no record | the branch's `name` | no |

A few things about GitHub that the files keep rather than hide:

- **Every pull request is also an issue.** GitHub's issue listing returns pull requests
  too, and both are kept. A record in `issue.jsonl` whose payload has a `pull_request` key is
  the issue side of a change request: its reactions and comment count live only there. The
  change request itself is in `change-request.jsonl`.
- **A comment on a pull request's conversation is an issue comment.** It is in
  `comment.jsonl`. A comment on a line of its diff is a review comment, in
  `review-comment.jsonl`, and carries the `pull_request_review_id` of the review it was part
  of.
- **Asset manifests ride inside releases.** Every release payload lists its assets (name,
  label, size, content type, digest where GitHub reports one, download count and URL). The
  asset bytes are not downloaded. Download counts change without the release changing, so a
  later capture records a new version of a release whose downloads moved.
- **A class that has never had anything in it has no file.** The manifest says `captured` with
  `observed: 0`, which is a different fact from `could-not-look` and reads as one.

## A record

Every line is one JSON object in the canonical form below. Pretty-printed, one of this
repository's tags looks like this:

```json
{
  "captured_at": "2026-09-18T18:39:08Z",
  "class": "tag",
  "forge": "github",
  "native_class": "tag",
  "native_id": "vibey-v1.0.0",
  "payload": {
    "commit": {
      "sha": "4e9adf18b660a9be8b6a8a9b20b879d58325d9d4",
      "url": "https://api.github.com/repos/the-vibey-project/vibey/commits/4e9adf18b660a9be8b6a8a9b20b879d58325d9d4"
    },
    "name": "vibey-v1.0.0",
    "node_id": "REF_kwDOT4w2PLZyZWZzL3RhZ3MvdmliZXktdjEuMC4w",
    "tarball_url": "https://api.github.com/repos/the-vibey-project/vibey/tarball/refs/tags/vibey-v1.0.0",
    "zipball_url": "https://api.github.com/repos/the-vibey-project/vibey/zipball/refs/tags/vibey-v1.0.0"
  },
  "payload_sha256": "c1882e6b383efdb1cfe57914a21e04612a7d1b606f72279f1e6a2878e282790b",
  "prev": null,
  "repository": "the-vibey-project/vibey",
  "schema": "vibey.forge-record/1",
  "sha256": "1ba0cafd6d58e26d39a9be17e194767bb5d82e3ef36d191fe69473f4599918d2"
}
```

| Field | Meaning |
|---|---|
| `schema` | Always `vibey.forge-record/1`. A change to this table is a new number. |
| `forge` | The forge the record was read from: `github`, `forgejo`, and so on. The only envelope value that names a forge. |
| `repository` | `owner/name` on that forge. |
| `class` | The forge-neutral class, which is also the file's name. |
| `native_class` | The neutral table's name for the kind of object, which is GitHub's name for it (`pull_request_review`), on every forge. |
| `native_id` | The forge's identifier for the object, always a string. Stable across edits, so every version of one object shares it. |
| `captured_at` | When the walk of this class began, UTC, to the second. The object was observed in this state no earlier than this moment. |
| `payload` | The forge's JSON for the object, verbatim: every field, in the forge's own names. The exception is `review` read through an adapter (any forge but GitHub): the adapter returns a normalised review, so the payload has four keys (`id`, `author`, `verdict`, `body`). |
| `payload_sha256` | The SHA-256 of the payload's canonical form: the content's identity. Two records with the same value hold the same content. |
| `prev` | The `sha256` of the record before this one in the same file, or `null` for the first. |
| `sha256` | The SHA-256 of the canonical form of every other field of this record, `prev` included: the record's seal. |

**Point in time.** The state of an object as of a moment is its latest record with a
`captured_at` at or before that moment. Records are only ever appended, so an earlier state
is never overwritten, only followed.

```bash
vibey-gh forge-state forge-state-dir --issue 12 --as-of 2026-09-18T12:00:00Z
vibey-gh forge-state forge-state-dir --class label --native-id 4242 --as-of 2026-09-18
```

`forge-state` reads the snapshot back and asks nothing of a forge. It prints the payload on
stdout (so it pipes into `jq`) and the record's `captured_at`, its seal and when the latest
capture began on stderr. `--issue` takes the number people say; `--class` with `--native-id`
takes any class by the id the record holds. Every record on the way passes the same checks the
capture applies, so a damaged class file is refused rather than answered from.

It exits 0 when it found a record, 1 when it has none to give or the snapshot cannot be read,
and 2 for a moment or arguments that name no query. There are two kinds of "none", and neither
is "it did not exist": the object was recorded but first at a later moment, or the snapshot
holds no record of it at all. A snapshot sees neither creation nor deletion; a record means
"this state, first seen then", and an object that has not changed since has no record at later
captures.

## The canonical form, and checking a chain

Every digest is taken over one serialisation: the JSON with its keys sorted at every level,
no whitespace between tokens (`,` and `:` as separators), non-ASCII characters escaped as
`\uXXXX`, encoded as UTF-8. In Python that is
`json.dumps(value, sort_keys=True, separators=(",", ":")).encode()`. It is byte for byte the
form the vibey ledger hashes its events in, so a record sealed here verifies there.

The lines on disk *are* that form, which makes a chain checkable with nothing but a standard
library. This checks one file, and prints its head, which should equal the manifest's:

```python
import hashlib, json, sys

head = None
for number, line in enumerate(open(sys.argv[1], "rb"), start=1):
    record = json.loads(line)
    seal = record.pop("sha256")
    canonical = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    assert hashlib.sha256(canonical).hexdigest() == seal, f"line {number}: seal broken"
    assert record["prev"] == head, f"line {number}: chain broken"
    head = seal
print(head)
```

A line edited, removed or moved breaks the chain at that line. `vibey-gh forge-snapshot
--verify DIR` does this walk for a whole snapshot (below).

The store refuses to append to a file holding anything it did not write: a line that is not
a record, a record of another repository or forge, or a line whose write never finished.
Every file is read back, and so checked, before the forge is asked anything, so a snapshot
that cannot be extended is refused with nothing written.

## The manifest

`manifest.json` is rewritten, whole, at the end of every capture. It is an index over the
class files, which remain the record; everything in it except the exclusions and the
cursors can be recomputed from them.

| Field | Meaning |
|---|---|
| `schema` | `vibey.forge-manifest/1`. |
| `record_schema` | The record schema the class files hold. |
| `forge`, `repository` | What this snapshot is of. A capture into a directory holding another repository is refused. |
| `captured_at` | When this capture began. |
| `since` | The moment this capture started from, or `null` for a full one. |
| `clock_skew_seconds` | The clock allowance this capture used for its cursors. |
| `complete` | `true` when every selected class was captured and no class the forge's API exposes is unaccounted for (`inventory`). |
| `resume_since` | Where the next capture can resume from, or `null` when some resumable class has never been captured completely. |
| `classes` | One entry for every class this command knows, selected or not. |
| `excluded` | Every artifact class this capture did not hold, each with its reason. |
| `inventory` | What the capture was held to: the checked-in list of what the forge's API exposes. `sha256` names the list, `verified` says whether it was read in full from the forge's API description, and `unaccounted` lists the classes it exposes that are neither captured nor excluded (`null` for a forge nobody has listed). `null` itself when the capture was made without a list. |

Each entry in `classes`:

| Field | Meaning |
|---|---|
| `status` | `captured`, `could-not-look`, or `not-selected`. |
| `problem` | Why the forge could not be asked, word for word; empty unless `could-not-look`. |
| `captured_at` | When this class's walk began; `null` if it was not selected. |
| `observed` | How many objects the forge returned; `null` unless `captured`. |
| `appended` | Records written by this capture. |
| `unchanged` | Objects whose content matched the latest record already held. |
| `records` | Records in the file after this capture. |
| `head` | The `sha256` of the file's last record, or `null` for an empty chain. |
| `cursor` | The class's resume point, or `null` for a class that is walked whole. |

`could-not-look` covers a missing `gh`, an unauthenticated or rate-limited client, a failed
call, and an answer of the wrong shape. None of them is ever written down as a class with
nothing in it.

## What is not captured

A capture holds the classes above, and names everything else in the manifest's
`excluded` list with a reason, so that nothing a repository holds is dropped without saying
so. The list, as this version writes it:

| Class | Why not |
|---|---|
| `review-thread` | Whether a review thread is resolved exists only in the GraphQL API. The comments are captured; their thread's resolution is not. |
| `reaction` | Who reacted, and with what, is one call per item. The per-item totals are captured. |
| `edit-history` | Earlier versions of an edited body are not read. A later capture records a later edit. |
| `single-item-detail` | Some fields exist only when one item is fetched by number: an issue's `closed_by`, a change request's `merged_by`, mergeability, and commit, file and line counts. |
| `deletion` | A deleted artifact is never returned again, and there are no tombstones. |
| `release-asset-content` | Asset manifests are captured; asset bytes are not downloaded. |
| `discussion` | Discussions exist only in the GraphQL API. |
| `project` | Projects belong to an account, not the repository, and exist only in the GraphQL API. |
| `collaborator` | Needs administration permission, and is personal data. |
| `git-object` | Commits, trees, blobs and branches, `refs/pull/*` among them, are git itself: `git clone --mirror` is their lossless snapshot. Tags are captured as the forge lists them. |
| `wiki` | A git repository of its own, kept by cloning it. |
| `deployment` | Deployments and environments are not read. |
| `webhook` | Needs administration permission, and holds secrets. |
| `secret` | Write-only by design: the forge never returns a value, and nothing here asks. |
| `variable` | Actions variables are not read. |
| `security-alert` | Security alerts and advisories are permission-gated and sensitive. |
| `package` | Packages belong to the owning account. |
| `stargazer-watcher-fork` | Other accounts' relationships to the repository, not its own state. |
| `pages` | The Pages configuration is not read. |
| `sub-issue` | Sub-issue links and issue types are not read. |
| `pinned-issue` | Exists only in the GraphQL API. |
| `autolink` | Needs administration permission to read. |
| `deploy-key` | Needs administration permission to read. |
| `custom-property` | Set by the organisation; not read. |
| `app-installation` | Which apps are installed on a repository is an account setting. |
| `attestation` | Build attestations are signed by the workflow that made them. |
| `codespace` | Codespaces and coding agents are per-user working environments. |
| `dependency-graph` | Derived from the files in the repository. |
| `dispatch` | A repository dispatch is a write-only trigger. |
| `import` | A source import is a migration job, not repository history. |
| `interaction-limit` | A temporary moderation setting. |
| `mirror` | Mirror configuration holds credentials for another host. |
| `notification` | Notifications belong to the account reading them. |
| `repository-event` | The activity feed repeats events the artifact classes already hold. |
| `signing-key` | Signing keys are account material. |
| `time-tracking` | Tracked time is read one issue at a time. |
| `attachment` | Files attached to issues and comments are not downloaded. |
| `git-hook` | Server-side Git hooks need administration permission. |
| `issue-dependency` | Which issues block or depend on which is not read. |
| `runner` | Registered runners are machines, not repository history. |

### Held against the API

The two lists above say what a capture reads and what it declines. They do not say whether
the two together cover what the forge offers. `src/vibey/infrastructure/gh/data/forge-api-classes.json` does:
for each forge, every repository-scoped group its API description publishes, mapped to the
forge-neutral class it belongs to. Each capture compares that list with the captured and
excluded classes, records the result as `inventory` in the manifest, and is not `complete`
while any class the API exposes has no home. A test holds the shipped list to the same rule,
so adding an API group without deciding what becomes of it fails the suite.

The GitHub list was read in full from GitHub's published OpenAPI description, and the Forgejo
list from the swagger document Codeberg serves (versions and dates in the file). The Forgejo
path keys were read through a text-extracting fetch in two overlapping passes, not parsed
from the raw file; re-reading it from a parsed copy on the Forgejo host remains a worthwhile
check.

A class left out with `--classes` is added to the list for that capture, with the reason
that it was not selected, and its file and chain are left exactly as they were.

## Restoring into Forgejo

```bash
vibey-gh forge-replay forge-state                        # the plan; writes and asks nothing
vibey-gh forge-replay forge-state --apply --repo owner/name --out forge-restored
```

The target is an empty Forgejo repository, reached through `[platform]` (its host and the
environment variable holding its token). Mirror the git history first (`git clone --mirror`,
then push); this restores only what git does not carry.

It writes what Forgejo's API lets a restore write, then captures the target into `--out`,
compares what came back, and writes `round-trip.json`: the instance, both repositories, the
date, both manifest digests, the id mapping, the exclusions and every difference.

| Class | What is written | When an object is left out |
|---|---|---|
| `label` | name, colour, description | never |
| `milestone` | title, description, open or closed, due date | never |
| `tag` | the name, at the commit it named | the commit is not on the target, or the tag already points elsewhere (it is never moved) |
| `release` | tag, name, notes, draft and prerelease flags | its tag is not on the target: a release never invents one |
| `issue` | title, body, labels, open or closed | never |
| `change-request` | title, body, base, head, labels, open or closed | merged, from a fork, a branch missing on the target, or refused by the target (409 or 422) |
| `comment` | body, on the restored issue or change request | what it hangs on is not restored |
| `review` | body, as a **comment** review naming the source verdict | pending, or its change request is not restored |

A restored review approves nothing: writing `APPROVED` under the token's account would
manufacture an approval.

Never written, each listed with its reason whenever the snapshot holds it: review comments
(a diff position cannot be carried), commit comments and check runs (no write verb), commit
statuses (writing one would assert a check that never ran), timeline events, traffic,
workflow runs, repository metadata, rulesets and branch protection (declared in the
repository and reconciled, never replayed). Also lost: ids, numbers, authors, timestamps,
assignees, an issue's milestone, reactions, edit history, release assets and tag messages.

- Each restored issue, change request, comment, review, release and milestone starts with a
  notice saying it was machine-restored, from where and by whom, then a hidden marker naming
  the source object. The author is written without an `@`, but mentions inside the original
  body are kept verbatim and the target will notify them.
- The marker makes a rerun safe: what an earlier run restored is reused. A target holding any
  other milestone, issue, change request, comment or release is refused before anything is
  written.
- `--per-page` must not exceed the server's `MAX_RESPONSE_ITEMS` (Forgejo's default is 50).

Labels, issues and comments have been run against a real Forgejo 17.0.5
([evidence](../evidence/forgejo-round-trip-2026-12-27/run.txt)). Milestones, tags, releases,
change requests and reviews have been tested against an in-memory Forgejo only
([vibey#136](https://github.com/the-vibey-project/vibey/issues/136)).

## Verifying a snapshot

```bash
vibey-gh forge-snapshot --verify DIR
```

Walks every class file and the manifest in `DIR` and reads nothing from the forge: no network,
no `gh`, no credentials. Each line goes through the same checks the store applies before it
appends, and each file's record count and head are compared with what the manifest says. It
exits 0 when the snapshot is intact and 1 otherwise, naming the first break in each file as
`BROKEN <class>:<line> [<kind>] <detail>` on stderr. `--verify` and `--out` are mutually
exclusive; giving neither or both exits 2.

| Kind | What it means |
|---|---|
| `malformed` | the line is not a record of this forge, repository and class |
| `non-canonical` | the line is not in the canonical form it was sealed in |
| `bad-seal` | the line was edited after it was sealed |
| `bad-payload` | the payload does not match its `payload_sha256` |
| `broken-link` | `prev` is not the seal of the line before: a line was removed or moved |
| `head-mismatch` | the file ends earlier than, or somewhere other than, the manifest says |
| `manifest-behind` | the file holds more records than the manifest: a capture was interrupted |
| `missing-file` | the manifest records a class the directory does not hold |
| `unlisted-file` | a `.jsonl` file the manifest does not name |
| `manifest-unreadable` | no manifest, or not a `vibey.forge-manifest/1` one; nothing else is checked |

## One envelope on every forge

A record has exactly these fields, whichever forge it was read from: `schema`, `forge`,
`repository`, `class`, `native_class`, `native_id`, `captured_at`, `payload`,
`payload_sha256`, `prev` and `sha256`. The manifest and each of its class entries have one
shape too. A test captures the same logical repository from GitHub and from Forgejo and holds
both to those lists, so they cannot drift apart.

A class the forge's adapter cannot list is `could-not-look` with the adapter's reason, never an
empty `captured` class. The Forgejo adapter lists `issue`, `change-request`, `release` and
`label` today; `comment`, `review-comment`, `milestone` and `tag` are `could-not-look` on it,
and `review` is captured empty, because its adapter returns no reviews yet.

## What comes next

This slice is S1 of vibey#136. The rest, in order:

- **S2, a `--verify` walk:** shipped (#1570); see [Verifying a snapshot](#verifying-a-snapshot).
- **S3, more classes:** the exclusions above that the REST API can serve, starting with
  timelines, commit comments and repository metadata.
- **S4, the vibey ledger writer:** built (vibey#1573). `vibey ledger forge-capture` writes the
  same sealed records into `forge_record`, redacting credentials before it seals them. Still
  owed: per-class redaction paths with counts in the manifest, and tiering (vibey#114).
  Records are not published.
- **S5, the round trip:** restore a snapshot into a clean Forgejo, capture it again, and
  compare. The acceptance proof of #136, and it needs a Forgejo to run against.
