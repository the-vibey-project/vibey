# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
import os
import re
from collections.abc import Sequence
from typing import Any, cast

from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.gh_transport import GhTransport
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import GhTransportInterface
from vibey.infrastructure.gh.services.interfaces.github_state_interface import GithubStateInterface


class GithubState(GithubStateInterface):
    """Durable automation state carried in exactly one forge comment.

    Both pull-request and issue automation need the same three awkward things: a JSON payload
    hidden in an HTML comment so a human reads prose instead of a blob, a way to find the one
    comment holding it among ordinary conversation, and an update path that survives the three
    shapes GitHub hands back a comment identity in. That last part is why this is shared code
    rather than a copy in each module — the REST/GraphQL fallback below was written once in
    response to a real 404 and is not worth getting subtly different twice.

    Pull requests and issues are the same object to this API: `gh pr comment` and
    `gh issue comment` create, and `repos/{repo}/issues/comments/{id}` edits either one.

    The state comment is written through the forge adapter (`ForgeAdapterInterface`), so it
    lands on whichever forge `[platform]` names. `gh_json` and `repository` remain the GitHub
    CLI facade, kept for the commands that are still GitHub-only (`forge-snapshot`,
    `forecast`) and for the modules that have not yet moved onto the adapter.
    """

    _transport: GhTransportInterface = GhTransport()

    @staticmethod
    def gh_json(*args: str) -> Any:
        return GithubState._transport.json(args)

    @staticmethod
    def marker_pattern(marker: str) -> re.Pattern[str]:
        """The regex that finds one automation's state payload and nothing else's."""
        return re.compile(r"<!-- " + re.escape(marker) + r":(\{.*?\}) -->", re.DOTALL)

    @staticmethod
    def parse_payload(
        comments: Sequence[dict[str, Any] | str], pattern: re.Pattern[str]
    ) -> dict[str, Any] | None:
        """The newest valid payload, ignoring ordinary or malformed comments."""
        for item in reversed(comments):
            body = item if isinstance(item, str) else str(item.get("body", ""))
            match = pattern.search(body)
            if not match:
                continue
            try:
                # The pattern captures a brace-delimited group, so successful JSON here is
                # always an object; a malformed one belongs to some other comment entirely.
                return cast(dict[str, Any], json.loads(match.group(1)))
            except json.JSONDecodeError:
                continue
        return None

    @staticmethod
    def render_body(marker: str, payload: dict[str, Any], heading: str, summary: str) -> str:
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return f"<!-- {marker}:{encoded} -->\n## {heading}\n\n{summary.strip()}\n"

    @staticmethod
    def repository() -> str:
        """The `owner/name` every `gh` call is given explicitly rather than inferring."""
        name = os.environ.get("GH_REPO")
        if not name:
            name = str(
                GithubState.gh_json("repo", "view", "--json", "nameWithOwner")["nameWithOwner"]
            )
        return name

    @staticmethod
    def upsert_comment(
        number: int,
        body: str,
        comments: Sequence[dict[str, Any]],
        pattern: re.Pattern[str],
        *,
        subject: str = "pr",
        error: str = "could not persist automation state",
        forge: ForgeAdapterInterface | None = None,
    ) -> None:
        """Create the state comment, or edit the existing one in place."""
        forge = ForgeSelector().resolve(forge)
        name, problem = forge.repository_name()
        if problem:
            raise RuntimeError(problem)
        bound = forge.for_repository(name)
        existing: dict[str, Any] | None = None
        for comment in reversed(comments):
            if pattern.search(str(comment.get("body", ""))):
                existing = comment
                break
        if existing is not None:
            ok, problem = bound.update_comment(existing, body)
        elif subject == "pr":
            ok, problem = bound.comment_on_change_request(number, body)
        else:
            ok, problem = bound.comment_on_issue(number, body)
        if not ok:
            raise RuntimeError(f"{error}: {problem}")
