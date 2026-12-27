# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The `vibey-gh forge` verbs for checks, runs, refs, files, releases and settings (#2641).

A verb that reads prints a bare value, or nothing when the forge says there is no such
object; exit status 1 means the forge could not answer or refused. `file show` is the one
exception: an empty file is a real answer, so an absent one exits `ABSENT`.

`release view` and `ref delete` go through the neutral forge adapter and work on every
forge. The rest are GitHub's own objects (`GitHubPipelineSteps`) and are refused elsewhere.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.services.git_hub_pipeline_steps import GitHubPipelineSteps
from vibey.infrastructure.gh.services.interfaces.forge_adapter_interface import (
    ForgeAdapterInterface,
)
from vibey.infrastructure.gh.services.interfaces.forge_step_command_interface import (
    ForgeStepCommandInterface,
)
from vibey.infrastructure.gh.services.interfaces.git_hub_pipeline_steps_interface import (
    GitHubPipelineStepsInterface,
)


class ForgeStepCommand(ForgeStepCommandInterface):
    """Implements `ForgeStepCommandInterface`."""

    ABSENT = 3

    ORIGIN_FIELDS = ("baseRefOid", "headRepository")

    DEFAULT_RUN_LIMIT = 20

    def run_neutral(self, args: argparse.Namespace, forge: ForgeAdapterInterface) -> int:
        if args.noun == "release":
            release, problem = forge.release_by_tag(args.tag)
            return self._value(None if release is None else release.tag, problem)
        return self._finished(*forge.delete_branch(args.branch))

    def run_steps(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        handler = getattr(self, "_" + args.step.replace("-", "_"))
        status: int = handler(args, steps)
        return status

    # ------------------------------------------------------------------ one method a verb

    def _dispatch_workflow(
        self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface
    ) -> int:
        return self._finished(
            *steps.dispatch_workflow(args.workflow, ref=args.ref, fields=args.field)
        )

    def _create_check_run(
        self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface
    ) -> int:
        return self._finished(
            *steps.create_check_run(
                args.name,
                sha=args.sha,
                conclusion=args.conclusion,
                title=args.title,
                summary=args.summary,
            )
        )

    def _list_check_runs(
        self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface
    ) -> int:
        return self._value(*steps.check_runs(args.sha))

    def _commit_change_request(
        self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface
    ) -> int:
        return self._value(*steps.commit_change_request(args.sha, open_only=args.open))

    def _branch_head(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._value(*steps.branch_head(args.branch))

    def _branch_protected(
        self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface
    ) -> int:
        return self._value(*steps.branch_protected(args.branch))

    def _compare_status(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._value(*steps.compare_status(args.base, args.head))

    def _compare_diff(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._raw(*steps.compare_diff(args.base, args.head))

    def _diff(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._raw(*steps.change_request_diff(args.number))

    def _present_paths(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        paths, problem = steps.present_paths(args.number)
        return self._lines(paths, problem)

    def _origin(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        facts, problem = steps.change_request_origin(args.number)
        return self._value(None if facts is None else facts[args.field], problem)

    def _show_file(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        content, problem = steps.file_content(args.path, ref=args.ref)
        if problem:
            return self._refused(problem)
        if content is None:
            print(f"vibey-gh: forge: no {args.path} at {args.ref}", file=sys.stderr)
            return ForgeStepCommand.ABSENT
        args.output.write_bytes(content)
        return 0

    def _view_run(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        record, problem = steps.run_record(args.run_id)
        return self._field(record, problem, args.field)

    def _list_runs(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._lines(
            *steps.run_ids(
                workflow=args.workflow,
                branch=args.branch,
                commit=args.commit,
                status=args.status,
                limit=args.limit,
            )
        )

    def _failed_log(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._raw(*steps.failed_log(args.run_id))

    def _download(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._finished(*steps.download_artifact(args.run_id, args.name, args.dir))

    def _upload_assets(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._finished(*steps.upload_release_assets(args.tag, args.files))

    def _has_any(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._value(*steps.has_any(args.collection))

    def _view_repository(
        self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface
    ) -> int:
        settings, problem = steps.repository_settings()
        return self._field(settings, problem, args.field)

    def _update_repository(
        self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface
    ) -> int:
        settings = json.loads(args.input.read_text(encoding="utf-8"))
        if not isinstance(settings, dict):
            return self._refused(f"{args.input} does not hold a JSON object")
        return self._finished(*steps.update_repository(settings))

    def _topics(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        if args.set is None:
            return self._lines(*steps.topics())
        declared = json.loads(args.set.read_text(encoding="utf-8"))
        names = declared.get("names") if isinstance(declared, dict) else None
        if not isinstance(names, list):
            return self._refused(f'{args.set} does not hold {{"names": [...]}}')
        return self._finished(*steps.replace_topics([str(name) for name in names]))

    def _security(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        if args.enabled is None:
            return self._value(*steps.security_setting(args.name))
        return self._finished(*steps.set_security_setting(args.name, args.enabled))

    def _permission(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._value(*steps.permission(args.user))

    def _setup_git(self, args: argparse.Namespace, steps: GitHubPipelineStepsInterface) -> int:
        return self._finished(*steps.setup_git_credentials())

    # ------------------------------------------------------------------ answers

    def _value(self, value: Any, problem: str) -> int:
        if problem:
            return self._refused(problem)
        if value is not None:
            print(value if isinstance(value, str) else json.dumps(value, sort_keys=True))
        return 0

    def _field(self, record: dict[str, Any] | None, problem: str, field: str) -> int:
        if problem:
            return self._refused(problem)
        if record is None:
            return 0
        if not field:
            return self._value(record, "")
        if field not in record:
            return self._refused(f"the forge did not report {field!r}")
        return self._value(record[field], "")

    def _lines(self, items: list[Any] | None, problem: str) -> int:
        if problem:
            return self._refused(problem)
        for item in items or ():
            print(item)
        return 0

    def _raw(self, text: str | None, problem: str) -> int:
        if problem:
            return self._refused(problem)
        sys.stdout.write(text or "")
        return 0

    def _finished(self, done: bool, problem: str) -> int:
        return 0 if done else self._refused(problem)

    @staticmethod
    def _refused(problem: str) -> int:
        print(f"vibey-gh: forge: {problem}", file=sys.stderr)
        return 1

    # ------------------------------------------------------------------ the command line

    @staticmethod
    def declare(
        nouns: argparse._SubParsersAction[argparse.ArgumentParser],
        requests: argparse._SubParsersAction[argparse.ArgumentParser],
        repo: argparse.ArgumentParser,
    ) -> None:
        def add(
            group: argparse._SubParsersAction[argparse.ArgumentParser],
            verb: str,
            step: str,
            text: str,
            *,
            repeat: bool,
        ) -> argparse.ArgumentParser:
            """`step` names the method; `repeat` says a transient failure may be retried."""
            made = group.add_parser(verb, parents=[repo], help=text)
            made.set_defaults(step=step, repeat=repeat)
            return made

        def noun(name: str, text: str) -> argparse._SubParsersAction[argparse.ArgumentParser]:
            return nouns.add_parser(name, help=text).add_subparsers(dest="verb", required=True)

        diff = add(requests, "diff", "diff", "print its unified diff", repeat=True)
        diff.add_argument("number", type=int)
        present = add(
            requests, "present-paths", "present-paths", "print the paths its head has", repeat=True
        )
        present.add_argument("number", type=int)

        workflows = noun("workflow", "a workflow")
        started = add(workflows, "dispatch", "dispatch-workflow", "start it", repeat=False)
        started.add_argument("workflow")
        started.add_argument("--ref", default="")
        started.add_argument("--field", action="append", default=[], help="name=value")

        checks = noun("check-run", "a commit's check runs")
        made = add(checks, "create", "create-check-run", "record a completed one", repeat=False)
        for flag in ("--name", "--sha", "--conclusion", "--title", "--summary"):
            made.add_argument(flag, required=True)
        listed = add(checks, "list", "list-check-runs", "print them as JSON", repeat=True)
        listed.add_argument("--sha", required=True)

        commits = noun("commit", "a commit")
        held = add(
            commits,
            "change-request",
            "commit-change-request",
            "print the change request that holds it",
            repeat=True,
        )
        held.add_argument("sha")
        held.add_argument("--open", action="store_true", help="only an open one")

        refs = noun("ref", "a branch")
        for verb, step, text in (
            ("sha", "branch-head", "print the commit it points at"),
            ("protected", "branch-protected", "print whether it is protected"),
        ):
            add(refs, verb, step, text, repeat=True).add_argument("branch")
        deleted = refs.add_parser("delete", parents=[repo], help="delete it")
        deleted.add_argument("branch")

        compares = noun("compare", "two commits")
        for verb, step, text in (
            ("status", "compare-status", "print how head stands against base"),
            ("diff", "compare-diff", "print the unified diff"),
        ):
            compared = add(compares, verb, step, text, repeat=True)
            compared.add_argument("base")
            compared.add_argument("head")

        files = noun("file", "a file at a commit")
        shown = add(files, "show", "show-file", "write its bytes to a file", repeat=True)
        shown.add_argument("path")
        shown.add_argument("--ref", required=True)
        shown.add_argument("--output", type=Path, required=True)

        runs = noun("run", "a workflow run")
        viewed = add(runs, "view", "view-run", "print its facts", repeat=True)
        viewed.add_argument("run_id", type=int)
        viewed.add_argument("--field", default="")
        found = add(runs, "list", "list-runs", "print the ids that match", repeat=True)
        for flag in ("--workflow", "--branch", "--commit", "--status"):
            found.add_argument(flag, default="")
        found.add_argument("--limit", type=int, default=ForgeStepCommand.DEFAULT_RUN_LIMIT)
        log = add(runs, "log-failed", "failed-log", "print its failed steps' log", repeat=True)
        log.add_argument("run_id", type=int)
        fetched = add(runs, "download", "download", "download one artifact", repeat=False)
        fetched.add_argument("run_id", type=int)
        fetched.add_argument("--name", required=True)
        fetched.add_argument("--dir", required=True)

        releases = noun("release", "a release")
        seen = releases.add_parser("view", parents=[repo], help="print its tag if it exists")
        seen.add_argument("tag")
        uploaded = add(releases, "upload", "upload-assets", "attach files", repeat=True)
        uploaded.add_argument("tag")
        uploaded.add_argument("files", nargs="+")

        repositories = noun("repository", "the repository")
        read = add(repositories, "view", "view-repository", "print its settings", repeat=True)
        read.add_argument("--field", default="")
        changed = add(repositories, "update", "update-repository", "change settings", repeat=True)
        changed.add_argument("--input", type=Path, required=True, help="a JSON object")
        topics = add(repositories, "topics", "topics", "print or replace topics", repeat=True)
        topics.add_argument("--set", type=Path, help='JSON: {"names": [...]}')
        has = add(repositories, "has", "has-any", "print whether it has any", repeat=True)
        has.add_argument("collection", choices=GitHubPipelineSteps.COLLECTIONS)
        secured = add(repositories, "security", "security", "read or set one", repeat=True)
        secured.add_argument("name", choices=GitHubPipelineSteps.SECURITY_SETTINGS)
        switch = secured.add_mutually_exclusive_group()
        switch.add_argument("--enable", dest="enabled", action="store_const", const=True)
        switch.add_argument("--disable", dest="enabled", action="store_const", const=False)

        permissions = noun("permission", "a collaborator's permission")
        granted = add(permissions, "view", "permission", "print it", repeat=True)
        granted.add_argument("user")

        auth = noun("auth", "git authentication")
        add(auth, "setup-git", "setup-git", "let git use the forge client's token", repeat=True)
