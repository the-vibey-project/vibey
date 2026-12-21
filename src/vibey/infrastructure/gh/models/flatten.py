# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import re


class Flatten:
    """Rebuild a branch as one commit on its base, with the message and trailers re-derived.

    Two gates send a branch here, and neither has another remedy. A commit authored through
    the GitHub web UI or API never meets `.githooks/commit-msg`, so it carries no provenance
    trailer and the Provenance gate refuses it — `check --apply` cannot repair that, because
    it writes file headers, not commit trailers. And the Conventional Commits normaliser
    refuses outright any range containing a merge commit, which is every range that took the
    integration branch into a topic branch. Both answers are the same one: rewrite the
    history.

    The guard is TREE EQUALITY BY CONSTRUCTION. The new commit is built with `git commit-tree`
    from the branch's EXISTING tree object, so nothing is staged, nothing is reset, and the
    working tree is never read — there is no step at which content can enter or leave. That
    matters because the hand procedure this replaces has a live failure mode: `reset --mixed`
    followed by `add -A`, in a worktree created before a merge that deleted files, stages
    those files back and silently reverts a merged pull request inside an unrelated commit.
    It was caught by reading a `--stat` and noticing the line count was too large, which is
    not a control. The invariant is asserted as well as constructed — the new commit's tree
    must equal the old HEAD's, or the ref does not move — because an invariant nobody checks
    is a comment.

    Tree equality is necessary and NOT sufficient, which is the second guard. `commit-tree
    <HEAD's tree> -p <base>` asserts that HEAD's tree is the whole of the base plus this
    branch, and when the base carries a commit the branch never merged that assertion is a
    lie the tree check cannot see — the tree is correctly HEAD's, and HEAD's tree is exactly
    what is wrong, because it never had those changes to lose. The one commit would delete
    them. So the base must be an ancestor of HEAD, and a base that is not one is refused
    naming the remedy that keeps both sides: merge the base in first, then flatten.

    A rewrite does not only move content. THREE things outside this repository are anchored to
    the commits it replaces, and all three were destroyed in silence until they were not.
    Inline review comments are anchored to commit SHAs, so a force-push marks every unresolved
    thread "outdated" and detaches it from the code it was about — that one is REFUSED by
    default and takes `orphan_comments` to say yes to on purpose, because 31 review comments
    were posted across five pull requests and 26 of them merged unaddressed. Issue-closing
    keywords live in commit messages and the trailer stripper ate them, so they are collected
    from the whole range and put back, the same treatment the breaking footers get and for the
    same reason: nothing else re-derives them. And every `#N` the range mentions leaves a
    "referenced this in commit <sha>" entry on that issue's or discussion's timeline for a sha
    that is about to stop existing — nothing can save those, so they are REPORTED rather than
    refused on.

    The thread check talks to the forge, and a check that could not be made must never read as
    a check that passed. `gh` missing, unauthenticated or failing is reported as exactly that,
    and the flatten proceeds. Knowing threads exist and orphaning them silently is the
    dangerous case; not knowing is a smaller and different one, and the two get different
    sentences rather than one comfortable one.

    Planning changes nothing and fetching does, so the fetch belongs to the rewrite and not to
    the plan: a dry run that moved `FETCH_HEAD` and the remote-tracking refs would be a
    mutation wearing a rehearsal's label. It reads the base as this clone already has it, and
    says so. The rewrite itself fetches first and REFUSES when that fetch fails, because the
    ancestry guard above is only as good as the ref it is asked about — a stale `origin/<base>`
    makes it agree about a base the remote has long since moved past, and the lease on the push
    protects the topic branch only, so the wrong parent goes up without a murmur.

    Both refs are pinned: `update-ref` takes the old LOCAL value, and the push takes a lease on
    the value this clone last saw the REMOTE holding — its remote-tracking ref, which is the
    thing somebody else's push makes stale — so anything that landed in between refuses rather
    than being clobbered. Pinning the pre-rewrite local SHA instead reads like the same
    protection and is not: a branch about to be flattened usually carries a commit that was
    never pushed, the remote has therefore never held that value, and the lease refuses the
    ORDINARY case every time. A branch the remote has never heard of is the one exception, and
    not a loosening: there is no remote value to pin, nothing a lease could protect, and a
    lease named anyway cannot be satisfied — so the FIRST push of a branch would fail, and fail
    wearing the one label it has not earned. WHICH remote is asked of the branch and not of the
    base: the base's remote is the one fetched from, and `--onto upstream/main` must not
    thereby send a topic branch to somebody else's fork.
    """

    COAUTHOR_KEY = "Co-Authored-By"

    _TRAILER_LINE = re.compile(r"^[A-Za-z][A-Za-z0-9-]*:(?:\s|$)")

    _BREAKING_LINE = re.compile(r"^BREAKING[ -]CHANGE:")

    _CLOSING_LINE = re.compile(
        r"^[ \t]*(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)[ \t]*:?[ \t]+"
        r"(?P<reference>(?:[\w.-]+/[\w.-]+)?#\d+)[ \t]*$",
        re.IGNORECASE,
    )

    _REFERENCE = re.compile(
        r"https://github\.com/(?P<owner>[\w.-]+/[\w.-]+)/(?:issues|discussions)/(?P<id>\d+)"
        r"|(?<![\w/])(?P<repository>[\w.-]+/[\w.-]+)?#(?P<number>\d+)\b"
    )

    _MERGE_SUBJECT = re.compile(
        r"Merge (?:pull request|branch|remote-tracking branch|commit|tag)\b"
    )

    _THREADS_PER_PAGE = 100

    _THREAD_PAGES = 20

    _THREADS_QUERY = """
query($owner:String!,$name:String!,$branch:String!,$after:String){
  repository(owner:$owner,name:$name){
    pullRequests(headRefName:$branch,states:OPEN,first:2){
      nodes{
        number
        reviewThreads(first:PER_PAGE,after:$after){
          pageInfo{hasNextPage endCursor}
          nodes{
            isResolved
            comments(first:1){nodes{path line originalLine body author{login}}}
          }
        }
      }
    }
  }
}
""".replace("PER_PAGE", str(_THREADS_PER_PAGE))

    _LEASE_REFUSED = re.compile(r"stale info|\[rejected\]")
