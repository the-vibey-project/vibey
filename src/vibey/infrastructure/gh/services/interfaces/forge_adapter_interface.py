# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The seam between everything vibey-gh decides and the forge it decides about (vibey
ADR-0016; #138).

Code above this seam asks forge-neutral questions and gets answers in the nouns of
`vibey.infrastructure.gh.models.forge`. An adapter below it turns each question into one forge's own call and
each answer back into those nouns. Nothing above the seam names a platform.

Every verb answers in one shape, `(value, problem)`, and the shape is the contract. It
comes from the clean-repo survey, which learned it the hard way: a forge that could not be
asked (no client installed, no credentials, a rate limit, an error envelope where a
listing belonged) must never read as a forge that answered "nothing". So `problem` is empty
exactly when the forge answered, and when it is not, `value` is empty and `problem` is one
sentence saying what went wrong. A caller that gets a problem knows it could not look, and
says so, rather than reporting that it looked and found nothing. No verb raises for any of
these; they are answers.

Only the verbs something already consumes are declared. A verb arrives with its first
caller (vibey-gh PR #186: never an interface without a consumer), so the adapter for a
new forge never has to implement a promise nobody has tested.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from vibey.infrastructure.gh.contracts.change_request import ChangeRequest
    from vibey.infrastructure.gh.models.branch_access import BranchAccess
    from vibey.infrastructure.gh.models.check_result import CheckResult
    from vibey.infrastructure.gh.models.forge_comment import ForgeComment
    from vibey.infrastructure.gh.models.forge_issue import ForgeIssue
    from vibey.infrastructure.gh.models.forge_release import ForgeRelease
    from vibey.infrastructure.gh.models.forge_review import ForgeReview
    from vibey.infrastructure.gh.models.issue_observation import IssueObservation
    from vibey.infrastructure.gh.models.pull_request_observation import PullRequestObservation


@runtime_checkable
class ForgeAdapterInterface(Protocol):
    """One repository on one forge, asked about in forge-neutral terms."""

    def for_repository(self, repository: str) -> ForgeAdapterInterface:
        """Return the same adapter bound to the repository namespace it will call."""
        ...

    def repository_name(self) -> tuple[str, str]:
        """The `owner/name` this adapter calls, and a problem."""
        ...

    def delete_branch(self, branch: str) -> tuple[bool, str]:
        """Deletes a branch on the forge, and a problem."""
        ...

    def fork_clone_url(self, owner: str, name: str) -> tuple[str, str]:
        """The HTTPS clone URL of the repository `owner/name` on this forge, and a problem."""
        ...

    def list_artifacts(
        self, forge_class: str, since: str | None = ..., page: int = ..., limit: int = ...
    ) -> tuple[list[dict[str, Any]], str]:
        """A paginated listing of a forge-neutral artifact class, and a problem.

        The adapter handles the native listing and returns a list of raw JSON objects.
        The `since` filter is applied if the class supports it.
        """
        ...

    def open_change_request_heads(self, *, limit: int) -> tuple[frozenset[str], str]:
        """The head branch names of up to `limit` open change requests, and a problem."""
        ...

    def delivery_issues(self, *, limit: int) -> tuple[tuple[IssueObservation, ...], str]:
        """Up to `limit` issues of every state, as the delivery forecast weighs them, and a
        problem. A forge that cannot say what the forecast needs refuses; it never answers
        with no issues."""
        ...

    def delivery_change_requests(
        self, *, limit: int
    ) -> tuple[tuple[PullRequestObservation, ...], str]:
        """Up to `limit` change requests of every state with their merge times, and a
        problem."""
        ...

    def releases(self, *, limit: int) -> tuple[tuple[ForgeRelease, ...], str]:
        """Up to `limit` releases, drafts included and marked, and a problem."""
        ...

    def get_change_request(self, number: int) -> tuple[ChangeRequest | None, str]:
        """A change request by number, and a problem."""
        ...

    def get_issue(self, number: int) -> tuple[ForgeIssue | None, str]:
        """An issue by number, and a problem."""
        ...

    def get_issue_thread(self, number: int) -> tuple[tuple[ForgeComment, ...], str]:
        """The comments of an issue or change request, and a problem."""
        ...

    def get_reviews(self, number: int) -> tuple[tuple[ForgeReview, ...], str]:
        """The reviews of a change request, and a problem."""
        ...

    def get_check_results(self, head_sha: str) -> tuple[tuple[CheckResult, ...], str]:
        """One `CheckResult` per check on the commit, and a problem."""
        ...

    def change_request_facts(
        self, number: int, *, fields: Sequence[str] = ()
    ) -> tuple[dict[str, Any] | None, str]:
        """A change request's facts, keyed as `forge.CHANGE_REQUEST_FACT_KEYS`.

        `fields` names the only facts the caller will read, so a forge that can ask for just
        those does, and needs no more permission than they do. An adapter may answer more."""
        ...

    def change_request_with_thread(self, number: int) -> tuple[dict[str, Any] | None, str]:
        """Its facts and conversation, keyed as `THREADED_CHANGE_REQUEST_FACT_KEYS`."""
        ...

    def change_request_text(self, number: int) -> tuple[tuple[str, str] | None, str]:
        """A change request's `(title, body)`, and a problem."""
        ...

    def change_request_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        """The bodies of a change request's comments, and a problem."""
        ...

    def changed_paths(self, number: int) -> tuple[tuple[tuple[str, ...], int] | None, str]:
        """Every path a change request touches, renames' old paths included, and how many
        files the forge listed; and a problem."""
        ...

    def open_change_request_numbers(self, *, base: str) -> tuple[tuple[int, ...], str]:
        """The numbers of the open change requests into `base`, ascending, and a problem."""
        ...

    def open_change_request_between(self, *, base: str, head: str) -> tuple[int | None, str]:
        """The open change request from `head` into `base`, not from a fork, and a problem."""
        ...

    def labelled_open_change_request_numbers(self, *, label: str) -> tuple[tuple[int, ...], str]:
        """The numbers of the open change requests that carry `label`, and a problem."""
        ...

    def open_change_request_branches(self, *, limit: int) -> tuple[tuple[ChangeRequest, ...], str]:
        """Up to `limit` open change requests, each with its head branch and fork flag."""
        ...

    def wait_for_checks(
        self, number: int, *, interval_seconds: int, timeout_seconds: int
    ) -> tuple[bool, str]:
        """Wait until a change request's checks settle; True when they all passed."""
        ...

    def comment_on_change_request(self, number: int, body: str) -> tuple[bool, str]:
        """Post a comment on a change request's conversation, and a problem."""
        ...

    def mark_ready(self, number: int) -> tuple[bool, str]:
        """Take a change request out of draft, and a problem."""
        ...

    def close_change_request(self, number: int) -> tuple[bool, str]:
        """Close a change request without merging it, and a problem."""
        ...

    def update_change_request_branch(self, number: int) -> tuple[bool, str]:
        """Merge the base forward into a change request's head branch, and a problem."""
        ...

    def create_change_request(
        self, *, base: str, head: str, title: str, body: str, draft: bool = ...
    ) -> tuple[int | None, str]:
        """Open a change request from `head` into `base`, as a draft when asked; its number,
        and a problem."""
        ...

    def update_change_request(self, number: int, *, title: str, body: str) -> tuple[bool, str]:
        """Replace a change request's title and body, and a problem."""
        ...

    def merge_change_request(
        self, number: int, *, method: str, commit_body: str | None = ..., bypass_rules: bool = ...
    ) -> tuple[bool, str]:
        """Merge a change request by `method`, bypassing rules only when asked, and a problem."""
        ...

    def secret_names(self) -> tuple[frozenset[str], str]:
        """The names of the repository's secrets (never their values), and a problem."""
        ...

    def tag_target(self, tag: str) -> tuple[str | None, str]:
        """The commit a tag points at: `(sha, "")` it exists, `(None, "")` the forge says it
        does not, `(None, problem)` the adapter could not ask."""
        ...

    def create_tag(self, tag: str, sha: str) -> tuple[bool, str]:
        """Create the tag `tag` at the commit `sha`, and a problem."""
        ...

    def release_by_tag(self, tag: str) -> tuple[ForgeRelease | None, str]:
        """The release made for `tag`: `(None, "")` when the forge says there is none."""
        ...

    def create_release(
        self, tag: str, *, target: str, title: str, generate_notes: bool
    ) -> tuple[ForgeRelease | None, str]:
        """A release for `tag`, and a problem. A forge with no notes generator answers
        `NotSupported` when `generate_notes` is asked for, rather than leaving the body empty."""
        ...

    def set_protected_ref(self, ref: str, protected: bool) -> tuple[bool, str]:
        """Sets the protection state of a ref, and a problem."""
        ...

    def get_protected_refs(self) -> tuple[frozenset[str], str]:
        """The set of protected ref names, and a problem."""
        ...

    def add_label(self, number: int, label: str) -> tuple[bool, str]:
        """Attach the label `label` to a change request, and a problem."""
        ...

    def remove_label(self, number: int, label: str) -> tuple[bool, str]:
        """Detach the label `label` from a change request, and a problem."""
        ...

    def create_label(
        self, name: str, *, colour: str, description: str, update_existing: bool
    ) -> tuple[bool, str]:
        """Create a label, or update an existing one only when asked, and a problem."""
        ...

    def comment_on_issue(self, number: int, body: str) -> tuple[bool, str]:
        """Add a comment to an issue, and a problem."""
        ...

    def create_issue_comment(self, number: int, body: str) -> tuple[str, str]:
        """Add a comment to an issue's conversation: the forge's id for it, and a problem.
        A forge that numbers change requests apart from issues refuses rather than guess."""
        ...

    def update_comment(self, comment: Mapping[str, Any], body: str) -> tuple[bool, str]:
        """Replace the body of a comment this adapter read, and a problem."""
        ...

    def issue_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        """An issue's facts, keyed by `ISSUE_FACT_KEYS`, and a problem."""
        ...

    def subject_facts(self, number: int) -> tuple[dict[str, Any] | None, str]:
        """An issue or change request by its number, keyed by `SUBJECT_FACT_KEYS`, and a problem."""
        ...

    def open_issues(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        """Up to `limit` open issues, each keyed by `ISSUE_FACT_KEYS`, and a problem."""
        ...

    def open_issue_bodies(self) -> tuple[tuple[dict[str, Any], ...], str]:
        """Every open issue as `{number, body}`, change requests left out, and a problem.
        The listing is whole: a forge that cannot give all of it says so."""
        ...

    def open_issue_summaries(self, *, limit: int) -> tuple[tuple[dict[str, Any], ...], str]:
        """Up to `limit` open issues as `{number, title, body, labels, createdAt}`, without
        their conversations, and a problem."""
        ...

    def issue_comment_bodies(self, number: int) -> tuple[tuple[str, ...], str]:
        """The bodies of an issue's comments, and a problem."""
        ...

    def create_issue(self, title: str, body: str, labels: Sequence[str]) -> tuple[int | None, str]:
        """Open an issue carrying `labels`; its number, and a problem."""
        ...

    def update_issue(self, number: int, title: str, body: str) -> tuple[bool, str]:
        """Replace an issue's title and body, and a problem."""
        ...

    def close_issue(self, number: int) -> tuple[bool, str]:
        """Close an issue as completed, and a problem."""
        ...

    def edit_issue_labels(
        self, number: int, *, add: Sequence[str], remove: Sequence[str]
    ) -> tuple[bool, str]:
        """Attach the labels in `add` to an issue and detach those in `remove`, and a problem."""
        ...

    def review_comment(self, number: int, comment_id: str) -> tuple[dict[str, Any] | None, str]:
        """One review comment on a change request, keyed by `REVIEW_COMMENT_KEYS`, and a problem."""
        ...

    def review_thread_page(self, head_ref: str, cursor: str) -> tuple[dict[str, Any], str]:
        """One page of the review threads on the open change requests whose head is `head_ref`,
        as the GitHub GraphQL envelope, and a problem."""
        ...

    # --- Branch rules ---

    def branch_rules(self, name: str, branch: str) -> tuple[dict[str, Any] | None, str]:
        """The protection ruleset called `name` on `branch`, as a ruleset document, and a
        problem. `(None, "")` says there is none yet."""
        ...

    def create_branch_rules(self, document: dict[str, Any]) -> tuple[bool, str]:
        """Create the protection a ruleset document declares, and a problem."""
        ...

    def update_branch_rules(self, rules_id: str, document: dict[str, Any]) -> tuple[bool, str]:
        """Replace the protection `rules_id` with what `document` declares, and a problem."""
        ...

    # --- Agency (#134) ---

    def branch_access(self, branch: str) -> tuple[BranchAccess | None, str]:
        """What this identity may do to `branch`, and a problem. `(None, "")` when the forge
        says the branch does not exist."""
        ...

    # --- Agency (#134) ---

    def token_scopes(self) -> tuple[frozenset[str] | None, str]:
        """The scopes the calling token holds, and a problem. `(None, "")` when the forge
        answered but the token publishes no scope list (a fine-grained or app token)."""
        ...
