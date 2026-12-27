# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`@vibey` on a GitHub discussion (#1593): read over GraphQL, answered with the label."""

from __future__ import annotations

import io
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from vibey.cli.gh.contracts.cli_services import CliServices
from vibey.cli.gh.services.cli import Cli
from vibey.infrastructure.gh.models.gh_config import GhConfig
from vibey.infrastructure.gh.services.conversation import Conversation
from vibey.infrastructure.gh.services.conversation_thread import ConversationThread
from vibey.infrastructure.gh.services.forge_selector import ForgeSelector
from vibey.infrastructure.gh.services.git_hub_discussions import GitHubDiscussions
from vibey.infrastructure.gh.services.git_hub_forge import GitHubForge
from vibey.infrastructure.gh.services.platform_config import PlatformConfig


@dataclass
class Scripted:
    """A transport that answers each call with the next scripted answer."""

    answers: list[tuple[Any, str]]
    calls: list[Sequence[str]] = field(default_factory=list)

    def survey(self, args: Sequence[str], *, cwd: Path | None = None) -> tuple[Any, str]:
        self.calls.append(args)
        return self.answers.pop(0)


def node(number: int, body: str, *replies: Mapping[str, Any], more: bool = False) -> dict[str, Any]:
    return {
        "id": f"DC_{number}",
        "databaseId": number,
        "body": body,
        "url": f"https://github.com/o/r/discussions/7#discussioncomment-{number}",
        "author": {"login": "owner"},
        "replies": {"pageInfo": {"hasNextPage": more}, "nodes": list(replies)},
    }


def page(*nodes: Mapping[str, Any], cursor: str = "", more: bool = False) -> tuple[Any, str]:
    discussion = {
        "id": "D_7",
        "number": 7,
        "title": "How?",
        "body": "@vibey how does the queue work?",
        "url": "https://github.com/o/r/discussions/7",
        "closed": False,
        "author": {"login": "owner"},
        "comments": {
            "pageInfo": {"hasNextPage": more, "endCursor": cursor},
            "nodes": list(nodes),
        },
    }
    return {"data": {"repository": {"discussion": discussion}}}, ""


def made(number: int) -> tuple[Any, str]:
    return {"data": {"addDiscussionComment": {"comment": {"databaseId": number}}}}, ""


def over(*answers: tuple[Any, str]) -> tuple[GitHubDiscussions, Scripted]:
    transport = Scripted(list(answers))
    return GitHubDiscussions(transport, "o/r", Path(".")), transport  # type: ignore[arg-type]


def test_a_thread_is_read_whole_opening_post_first() -> None:
    discussions, transport = over(
        page(node(1, "one", node(2, "nested")), cursor="c1", more=True), page(node(3, "three"))
    )
    subject = Conversation.fetch_discussion(7, discussions=discussions)
    assert [c["id"] for c in subject["comments"]] == ["opening-post", "1", "2", "3"]
    assert subject["discussionId"] == "D_7"
    assert not ConversationThread(subject).is_pull_request
    assert "after=c1" in transport.calls[1]
    assert "after=c1" not in transport.calls[0]


def test_a_mention_in_the_opening_post_is_answered_and_never_changes_files(tmp_path: Path) -> None:
    cfg = GhConfig(root=tmp_path)
    discussions, _ = over(page())
    subject = Conversation.fetch_discussion(7, discussions=discussions)
    comment = ConversationThread(subject).comment("opening-post")
    decision = Conversation.evaluate(comment, subject, cfg)
    assert not decision.may_change_files
    assert "# Untrusted conversation on discussion #7" in Conversation.context(
        subject, comment, cfg
    )


@pytest.mark.parametrize(
    ("answer", "problem"),
    [
        ((None, "HTTP 401"), "HTTP 401"),
        (([], ""), "without a data object"),
        (({"data": {"repository": None}}, ""), "has no discussion #7"),
        (page(node(1, "x", more=True)), "more than 100 replies"),
        (page(more=True), "no cursor"),
    ],
)
def test_a_thread_that_cannot_be_read_whole_is_refused(
    answer: tuple[Any, str], problem: str
) -> None:
    discussions, _ = over(answer)
    with pytest.raises(RuntimeError, match=problem):
        Conversation.fetch_discussion(7, discussions=discussions)


def test_the_reply_is_labelled_as_machine_speech(tmp_path: Path) -> None:
    cfg = GhConfig(root=tmp_path)
    discussions, transport = over(page(), made(9))
    assert Conversation.reply_to_discussion(7, "Here.", cfg, discussions=discussions) == ("9", "")
    assert f"body={cfg.conversation.machine_label}\n\nHere." in transport.calls[1]
    assert "discussion=D_7" in transport.calls[1]


@pytest.mark.parametrize(
    ("answer", "problem"),
    [((None, "forbidden"), "forbidden"), (({"data": {}}, ""), "did not return")],
)
def test_a_reply_github_did_not_record_is_a_problem(answer: tuple[Any, str], problem: str) -> None:
    discussions, _ = over(answer)
    made_id, said = discussions.add_comment("D_7", "x")
    assert made_id == ""
    assert problem in said


def test_the_state_comment_is_created_then_edited_in_place() -> None:
    discussions, transport = over(page(), made(9))
    state = Conversation.record_discussion(7, {"comment_id": 1}, discussions=discussions)
    assert state.interactions == 1
    stored = transport.calls[1][-1].removeprefix("body=")
    discussions, transport = over(page(node(9, stored)), ({"data": {}}, ""))
    again = Conversation.record_discussion(7, {"comment_id": 2}, discussions=discussions)
    assert again.interactions == 2
    assert "id=DC_9" in transport.calls[1]


@pytest.mark.parametrize("existing", [False, True])
def test_state_that_cannot_be_written_raises(existing: bool) -> None:
    stored = Conversation.state_body(Conversation.updated_state({"number": 7}, {}), "s")
    nodes = [node(9, stored)] if existing else []
    discussions, _ = over(page(*nodes), (None, "forbidden"))
    with pytest.raises(RuntimeError, match="could not persist conversation state: forbidden"):
        Conversation.record_discussion(7, {}, discussions=discussions)


class Recorded(Conversation):
    """The discussion verbs, recorded: what the command line chose."""

    calls: list[str] = []

    @staticmethod
    def reply_to_discussion(number, body, cfg, *, discussions=None):
        Recorded.calls.append(f"reply {number} {body}")
        return "9", ""

    @staticmethod
    def record_discussion(number, payload, *, discussions=None):
        Recorded.calls.append(f"record {number}")
        return Conversation.updated_state({"number": number}, payload)

    @staticmethod
    def fetch_discussion(number, *, discussions=None):
        Recorded.calls.append(f"fetch {number}")
        return {"number": number, "state": "OPEN", "discussionId": "D", "comments": []}


def test_the_command_line_takes_discussion(capsys: pytest.CaptureFixture[str]) -> None:
    Recorded.calls = []
    services = CliServices(conversation=Recorded, stdin=io.StringIO(""))
    for args in (
        ["evaluate"],
        ["reply", "--body", "Here."],
        ["record-response", "--input", json.dumps({"comment_id": 1})],
    ):
        argv = ["conversation", args[0], "--subject", "7", "--discussion", *args[1:]]
        assert Cli.main(argv, services=services) == 0
    assert Recorded.calls == ["fetch 7", "reply 7 Here.", "record 7"]
    capsys.readouterr()


def test_the_selector_binds_discussions_to_the_declared_repository(tmp_path: Path) -> None:
    platform = PlatformConfig(kind="github", repository="o/r")
    cfg = GhConfig(root=tmp_path, platform=platform)
    discussions = ForgeSelector().discussions(cfg, repository="o/other")
    assert isinstance(discussions, GitHubDiscussions)
    assert discussions.repository == "o/other"
    assert ForgeSelector().discussions(cfg).repository == "o/r"


def test_the_selector_refuses_a_forge_with_no_discussions(tmp_path: Path) -> None:
    cfg = GhConfig(
        root=tmp_path, platform=PlatformConfig(kind="forgejo", repository="o/r", declared=True)
    )
    with pytest.raises(ValueError, match="GitHub Discussions only"):
        ForgeSelector().discussions(cfg)


class Unnamed(GitHubForge):
    """A forge that cannot say which repository it serves."""

    def repository_name(self) -> tuple[str, str]:
        return "", "no repository here"


class UnnamedSelector(ForgeSelector):
    def automation(self, cfg: GhConfig | None = None, **kwargs: Any) -> GitHubForge:
        return Unnamed(root=str(cfg.root) if cfg else ".")


def test_the_selector_raises_when_the_repository_cannot_be_named(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="no repository here"):
        UnnamedSelector().discussions(GhConfig(root=tmp_path))
