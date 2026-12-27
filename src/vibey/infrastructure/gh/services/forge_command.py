# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""`vibey-gh forge`: the single forge operations a pipeline step needs (#2641, ADR-0017).

The verbs for change requests, issues and labels are here; those for checks, runs, refs,
files, releases and settings are `ForgeStepCommand`'s.

A workflow template calls these instead of the forge's own client, so the step asks the
configured forge (`[platform]`) through its adapter. `view --field` prints a bare value and
`find` prints nothing when there is no match, which is what the `--jq` expressions they
replace did. Exit status 1 when the forge could not answer or refused, with the reason on
stderr: an unanswered question is never printed as an empty answer.

Reads and label edits are asked again after a transient forge failure (`[forge_retry]`).
Creating and commenting are not: a timeout does not say whether the first call landed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.models.forge import Forge
from vibey.infrastructure.gh.services.forge_step_command import ForgeStepCommand
from vibey.infrastructure.gh.services.gh_retry import GhRetry
from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_command_interface import (
    ForgeCommandInterface,
)


class ForgeCommand(ForgeCommandInterface):
    """Implements `ForgeCommandInterface`."""

    DEFAULT_LIMIT = 200
    SAFE_TO_REPEAT = frozenset({"view", "find", "changed-paths", "label"})

    def run(self, args: argparse.Namespace, forge: ForgeAdapterInterface) -> int:
        repository = getattr(args, "repo", "")
        if repository:
            forge = forge.for_repository(repository)
        if args.noun in ("release", "ref"):
            return ForgeStepCommand().run_neutral(args, forge)
        if args.noun == "label":
            done, problem = forge.create_label(
                args.name,
                colour=args.colour,
                description=args.description,
                update_existing=args.update,
            )
            return self._finished(done, problem)
        if args.noun == "issue":
            return self._issue(args, forge)
        return self._change_request(args, forge)

    def _change_request(self, args: argparse.Namespace, forge: ForgeAdapterInterface) -> int:
        verb = args.verb
        if verb == "view":
            wanted = (args.field,) if args.field else ()
            facts, problem = forge.change_request_facts(args.number, fields=wanted)
            return self._view(facts, problem, args.field)
        if verb == "find":
            return self._find(args, forge)
        if verb == "create":
            number, problem = forge.create_change_request(
                base=args.base,
                head=args.head,
                title=args.title,
                body=self._body(args),
                draft=args.draft,
            )
            if problem:
                return self._refused(problem)
            print(number)
            return 0
        if verb == "changed-paths":
            found, problem = forge.changed_paths(args.number)
            if found is None:
                return self._refused(problem)
            for path in found[0]:
                print(path)
            return 0
        if verb == "comment":
            body = self._body(args)
            if args.once:
                bodies, problem = forge.change_request_comment_bodies(args.number)
                if problem:
                    return self._refused(problem)
                if any(args.once in existing for existing in bodies):
                    return 0
            return self._finished(*forge.comment_on_change_request(args.number, body))
        for label in args.remove:
            done, problem = forge.remove_label(args.number, label)
            if not done:
                return self._refused(problem)
        for label in args.add:
            done, problem = forge.add_label(args.number, label)
            if not done:
                return self._refused(problem)
        return 0

    def _issue(self, args: argparse.Namespace, forge: ForgeAdapterInterface) -> int:
        if args.verb == "view":
            return self._view(*forge.issue_facts(args.number), args.field)
        if args.verb == "comment":
            body = self._body(args)
            if args.once:
                bodies, problem = forge.issue_comment_bodies(args.number)
                if problem:
                    return self._refused(problem)
                if any(args.once in existing for existing in bodies):
                    return 0
            return self._finished(*forge.comment_on_issue(args.number, body))
        return self._finished(
            *forge.edit_issue_labels(args.number, add=args.add, remove=args.remove)
        )

    def _find(self, args: argparse.Namespace, forge: ForgeAdapterInterface) -> int:
        if args.base:
            number, problem = forge.open_change_request_between(base=args.base, head=args.head)
        else:
            requests, problem = forge.open_change_request_branches(limit=args.limit)
            number = next(
                (
                    item.number
                    for item in requests
                    if item.head_ref == args.head and not item.cross_repository
                ),
                None,
            )
            if number is None and not problem and len(requests) >= args.limit:
                problem = (
                    f"no match among the first {args.limit} open change requests; "
                    "raise --limit or name --base"
                )
        if problem:
            return self._refused(problem)
        if number is not None:
            print(number)
        return 0

    def _view(self, facts: dict[str, Any] | None, problem: str, field: str) -> int:
        if facts is None:
            return self._refused(problem)
        if not field:
            print(json.dumps(facts, sort_keys=True))
            return 0
        if field not in facts:
            return self._refused(f"the forge did not report {field!r}")
        value = facts[field]
        print(value if isinstance(value, str) else json.dumps(value, sort_keys=True))
        return 0

    @staticmethod
    def _body(args: argparse.Namespace) -> str:
        if args.body_file is None:
            return str(args.body)
        return Path(args.body_file).read_text(encoding="utf-8")

    def _finished(self, done: bool, problem: str) -> int:
        return 0 if done else self._refused(problem)

    @staticmethod
    def _refused(problem: str) -> int:
        print(f"vibey-gh: forge: {problem}", file=sys.stderr)
        return 1

    # ------------------------------------------------------------------ the command line

    @staticmethod
    def declare(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
        repo = argparse.ArgumentParser(add_help=False)
        repo.add_argument("--repo", default="", help="owner/name (default: this repository)")
        body = argparse.ArgumentParser(add_help=False)
        text = body.add_mutually_exclusive_group(required=True)
        text.add_argument("--body", help="the text")
        text.add_argument("--body-file", type=Path, help="read the text from this file")
        number = argparse.ArgumentParser(add_help=False)
        number.add_argument("number", type=int)
        labels = argparse.ArgumentParser(add_help=False)
        labels.add_argument("--add", action="append", default=[], help="a label to attach")
        labels.add_argument("--remove", action="append", default=[], help="a label to detach")

        nouns = parser.add_subparsers(dest="noun", required=True)

        requests = nouns.add_parser(
            "change-request", help="one pull or merge request"
        ).add_subparsers(dest="verb", required=True)
        view = requests.add_parser("view", parents=[number, repo], help="print its facts")
        view.add_argument(
            "--field",
            default="",
            choices=("", *Forge.CHANGE_REQUEST_FACT_KEYS, *ForgeStepCommand.ORIGIN_FIELDS),
            metavar="NAME",
        )
        find = requests.add_parser(
            "find", parents=[repo], help="print the open one from a branch of this repository"
        )
        find.add_argument("--head", required=True)
        find.add_argument("--base", default="")
        find.add_argument("--limit", type=int, default=ForgeCommand.DEFAULT_LIMIT)
        create = requests.add_parser("create", parents=[body, repo], help="open one")
        create.add_argument("--base", required=True)
        create.add_argument("--head", required=True)
        create.add_argument("--title", required=True)
        create.add_argument("--draft", action="store_true", help="open it as a draft")
        # No `--repo`: the GitHub adapter reads this listing from the clone's own repository.
        requests.add_parser("changed-paths", parents=[number], help="print every path it touches")
        comment = requests.add_parser("comment", parents=[number, body, repo], help="comment")
        comment.add_argument("--once", default="", help="skip when a comment holds this marker")
        requests.add_parser("label", parents=[number, labels, repo], help="edit its labels")

        issues = nouns.add_parser("issue", help="one issue").add_subparsers(
            dest="verb", required=True
        )
        issue_view = issues.add_parser("view", parents=[number, repo], help="print its facts")
        issue_view.add_argument(
            "--field", default="", choices=("", *Forge.ISSUE_FACT_KEYS), metavar="NAME"
        )
        issue_comment = issues.add_parser("comment", parents=[number, body, repo], help="comment")
        issue_comment.add_argument(
            "--once", default="", help="skip when a comment holds this marker"
        )
        issues.add_parser("label", parents=[number, labels, repo], help="edit its labels")

        label = nouns.add_parser("label", help="the repository's labels").add_subparsers(
            dest="verb", required=True
        )
        made = label.add_parser("create", parents=[repo], help="create a label")
        made.add_argument("name")
        made.add_argument("--colour", required=True, help="six hex digits")
        made.add_argument("--description", default="")
        made.add_argument("--update", action="store_true", help="update it if it exists")
        ForgeStepCommand.declare(nouns, requests, repo)
        return parser

    @classmethod
    def dispatch(cls, args: argparse.Namespace) -> int:
        try:
            cfg = InfrastructureGhConfig.load_config()
            step = getattr(args, "step", "")
            origin = args.noun == "change-request" and args.verb == "view"
            if origin and args.field in ForgeStepCommand.ORIGIN_FIELDS:
                step = args.step = "origin"
                args.repeat = True
            repeat = args.repeat if step else args.verb in cls.SAFE_TO_REPEAT
            retry = GhRetry(cfg.forge_retry) if repeat else None
            selector = args.services.forge_selector()
            if step:
                steps = selector.pipeline_steps(
                    cfg, repository=getattr(args, "repo", ""), retry=retry
                )
                return ForgeStepCommand().run_steps(args, steps)
            return cls().run(args, selector.automation(cfg, retry=retry))
        except (OSError, RuntimeError, ValueError) as exc:
            print(f"vibey-gh: forge: {exc}", file=sys.stderr)
            return 1
