# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations


class Forge:
    """The forge-neutral nouns: what vibey-gh talks about, whichever forge it is talking to.

    Everything above a forge adapter speaks in these, and never in a platform's own words. A
    GitHub pull request, a GitLab merge request and a Forgejo pull request are each a
    `ChangeRequest` here; a GitHub ruleset and a GitLab protected branch are each a
    `ProtectedRef`. The adapter translates, in both directions, and is the only code that
    knows which forge it is (#138, and this package's ADR 0001, which records the vocabulary
    as proposed until the operator ratifies it).

    Pure data: no I/O, no clock, nothing imported from this package. A seam may therefore
    name these the way it names `vibey.infrastructure.gh.services.infrastructure_gh_config`, which is declaring and not consuming.

    Each record carries its identity and nothing a verb has not needed yet. A field is added by
    the first verb that reads it from a real forge, never ahead of one, so the vocabulary never
    promises a shape no adapter has had to produce. `ForgeRelease` is the one a verb returns
    today; the rest name what the platform abstraction is about to need (#136, #145).
    """

    CHANGE_REQUEST_FACT_KEYS = (
        "number",
        "title",
        "body",
        "state",
        "isDraft",
        "mergeable",
        "mergeStateStatus",
        "reviewDecision",
        "statusCheckRollup",
        "author",
        "labels",
        "headRefOid",
        "headRefName",
        "baseRefName",
        "isCrossRepository",
        "changedFiles",
    )

    THREADED_CHANGE_REQUEST_FACT_KEYS = (
        "number",
        "title",
        "body",
        "state",
        "isDraft",
        "mergeable",
        "mergeStateStatus",
        "reviewDecision",
        "statusCheckRollup",
        "author",
        "labels",
        "headRefOid",
        "headRefName",
        "baseRefName",
        "isCrossRepository",
        "comments",
        "headRepository",
        "headRepositoryOwner",
    )

    ISSUE_FACT_KEYS = (
        "number",
        "title",
        "body",
        "state",
        "author",
        "labels",
        "comments",
        "createdAt",
        "url",
    )

    SUBJECT_FACT_KEYS = (
        "number",
        "title",
        "body",
        "state",
        "author",
        "labels",
        "comments",
        "url",
        "isPullRequest",
    )

    REVIEW_COMMENT_KEYS = (
        "id",
        "body",
        "user",
        "path",
        "line",
        "original_line",
        "diff_hunk",
        "pull_request_url",
    )
