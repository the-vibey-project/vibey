# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""GitHub Discussions over GraphQL, the only way GitHub serves them (#1593).

A discussion is read into the thread shape a conversation already works with: a number, a
title, a state, and comments that each carry an id, an author and a body. The opening post is
the first of them, so a mention written there is found like any other. Replies nested under a
comment are comments too.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.interfaces.forge_transport_interface import (
    ForgeTransportInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_discussions_interface import (
    GitHubDiscussionsInterface,
)


@dataclass(frozen=True)
class GitHubDiscussions(GitHubDiscussionsInterface):
    """Implements `GitHubDiscussionsInterface` for one `owner/name` repository."""

    transport: ForgeTransportInterface
    repository: str
    root: Path

    OPENING_POST = "opening-post"

    _COMMENT = "id databaseId body url author{login}"

    THREAD_QUERY = (
        "query($owner:String!,$name:String!,$number:Int!,$after:String){"
        "repository(owner:$owner,name:$name){discussion(number:$number){"
        "id number title body url closed author{login} "
        "comments(first:50,after:$after){pageInfo{hasNextPage endCursor} "
        f"nodes{{{_COMMENT} replies(first:100){{pageInfo{{hasNextPage}} nodes{{{_COMMENT}}}}}}}}}"
        "}}}"
    )

    ADD_MUTATION = (
        "mutation($discussion:ID!,$body:String!){"
        "addDiscussionComment(input:{discussionId:$discussion,body:$body}){comment{databaseId}}}"
    )

    UPDATE_MUTATION = (
        "mutation($id:ID!,$body:String!){"
        "updateDiscussionComment(input:{commentId:$id,body:$body}){comment{id}}}"
    )

    def subject(self, number: int) -> tuple[dict[str, Any] | None, str]:
        owner, _, name = self.repository.partition("/")
        comments: list[dict[str, Any]] = []
        cursor = ""
        while True:
            variables = ["--raw-field", f"owner={owner}", "--raw-field", f"name={name}"]
            variables += ["--field", f"number={number}"]
            if cursor:
                variables += ["--raw-field", f"after={cursor}"]
            data, problem = self._graphql(GitHubDiscussions.THREAD_QUERY, variables)
            if problem:
                return None, problem
            found = (data.get("repository") or {}).get("discussion")
            if not isinstance(found, dict):
                return None, f"{self.repository} has no discussion #{number}"
            page = found.get("comments") or {}
            for node in page.get("nodes") or []:
                nested = node.get("replies") or {}
                if (nested.get("pageInfo") or {}).get("hasNextPage"):
                    # A partial thread would be answered as if it were the whole one.
                    return None, f"a comment on discussion #{number} has more than 100 replies"
                comments.append(self._comment(node))
                comments += [self._comment(reply) for reply in nested.get("nodes") or []]
            info = page.get("pageInfo") or {}
            if not info.get("hasNextPage"):
                break
            cursor = str(info.get("endCursor") or "")
            if not cursor:
                return None, f"discussion #{number} has another page and no cursor to it"
        opening = {
            "id": GitHubDiscussions.OPENING_POST,
            "author": found.get("author") or {},
            "body": found.get("body") or "",
        }
        return {
            "number": int(found["number"]),
            "title": found.get("title") or "",
            "state": "CLOSED" if found.get("closed") else "OPEN",
            "url": found.get("url") or "",
            "isPullRequest": False,
            "discussionId": str(found["id"]),
            "comments": [opening, *comments],
        }, ""

    def add_comment(self, discussion_id: str, body: str) -> tuple[str, str]:
        data, problem = self._graphql(
            GitHubDiscussions.ADD_MUTATION,
            ["--raw-field", f"discussion={discussion_id}", "--raw-field", f"body={body}"],
        )
        if problem:
            return "", problem
        made = (data.get("addDiscussionComment") or {}).get("comment") or {}
        if not made.get("databaseId"):
            return "", "GitHub did not return the new discussion comment's id"
        return str(made["databaseId"]), ""

    def update_comment(self, node_id: str, body: str) -> tuple[bool, str]:
        _, problem = self._graphql(
            GitHubDiscussions.UPDATE_MUTATION,
            ["--raw-field", f"id={node_id}", "--raw-field", f"body={body}"],
        )
        return not problem, problem

    @staticmethod
    def _comment(node: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": str(node.get("databaseId") or node.get("id") or ""),
            "nodeId": str(node.get("id") or ""),
            "author": node.get("author") or {},
            "body": node.get("body") or "",
            "url": node.get("url") or "",
        }

    def _graphql(self, query: str, variables: list[str]) -> tuple[dict[str, Any], str]:
        value, problem = self.transport.survey(
            ["api", "graphql", "--raw-field", f"query={query}", *variables], cwd=self.root
        )
        if problem:
            return {}, problem
        data = value.get("data") if isinstance(value, dict) else None
        if not isinstance(data, dict):
            return {}, "`gh api graphql` answered without a data object"
        return data, ""
