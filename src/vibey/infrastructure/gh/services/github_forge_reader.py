# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import copy
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any
from urllib.parse import quote

from vibey.infrastructure.gh.models.forge_read import ForgeRead
from vibey.infrastructure.gh.models.forge_snapshot_interface_support import (
    Observation,
)
from vibey.infrastructure.gh.services.forge_class import ForgeClass
from vibey.infrastructure.gh.services.forge_snapshot import ForgeSnapshot
from vibey.infrastructure.gh.services.interfaces.forge_reader_interface import ForgeReaderInterface
from vibey.infrastructure.gh.services.interfaces.gh_transport_interface import GhTransportInterface
from vibey.infrastructure.gh.services.interfaces.github_forge_reader_interface import (
    GithubForgeReaderInterface,
)
from vibey.infrastructure.runners.services.credential_shapes import CredentialShapes


class GithubForgeReader(GithubForgeReaderInterface, ForgeReaderInterface):
    """Read GitHub snapshot classes through the existing ``gh`` transport.

    This compatibility reader keeps the snapshot command's established wire contract while
    the forge-neutral adapter reader is adopted by callers one verb at a time. It remains
    behind ``ForgeReaderInterface``: the snapshot orchestration never depends on GitHub's
    response types.
    """

    forge = "github"

    # A commit is named by a SHA-1 or SHA-256 object name, and only that goes into a path.
    _SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")

    # GitHub lists at most this many workflow runs for a `created` filter (its documented cap).
    _RUN_FILTER_CAP = 1000

    # What GitHub answers an administrator for a protected branch that has no classic
    # protection (a ruleset protects it). Anyone else is answered `Not Found`.
    _UNPROTECTED = "Branch not protected"

    def __init__(
        self,
        transport: GhTransportInterface,
        repository: str,
        *,
        per_page: int = ForgeSnapshot._MAX_PER_PAGE,
    ) -> None:
        if not ForgeSnapshot._REPOSITORY.fullmatch(repository):
            raise ValueError(f"not an owner/name repository: {repository!r}")
        if not 1 <= per_page <= ForgeSnapshot._MAX_PER_PAGE:
            raise ValueError(
                f"per_page must be between 1 and {ForgeSnapshot._MAX_PER_PAGE}: {per_page}"
            )
        self.repository = repository
        self._transport = transport
        self._per_page = per_page
        self._change_requests: dict[str | None, ForgeRead] = {}
        self._issue_reads: dict[str | None, ForgeRead] = {}

    def read(self, forge_class: str, since: str | None) -> ForgeRead:
        spec = ForgeClass.named(forge_class)
        if spec.name == "change-request":
            return self._pull_requests(spec, since)
        if spec.name == "review":
            return self._reviews(spec, since)
        if spec.name == "repository-metadata":
            return self._repository(spec)
        if spec.name == "check-run":
            return self._for_heads(spec, since, "check_runs")
        if spec.name == "commit-status":
            return self._for_heads(spec, since, None)
        if spec.name == "issue":
            return self._issues(spec, since)
        if spec.name == "timeline-event":
            return self._timelines(spec, since)
        if spec.name == "traffic":
            return self._traffic(spec)
        if spec.name == "workflow-run":
            return self._workflow_runs(spec, since)
        if spec.name == "ruleset":
            return self._rulesets(spec)
        if spec.name == "branch-protection":
            return self._protections(spec)
        return self._walk(spec, since)

    def _walk(self, spec: ForgeClass, since: str | None) -> ForgeRead:
        """One plain listing, filtered by GitHub's `since` where the class allows it."""
        path = spec.endpoint.format(repository=self.repository, per_page=self._per_page)
        if spec.since and since is not None:
            path += f"&since={since}"
        items, problem = self._listing(path)
        if problem:
            return ForgeRead(spec.name, spec.native_class, problem=problem)
        return self._observed(spec, items, self._high_water(items) if spec.cursor else None)

    def _listing(self, path: str) -> tuple[list[dict[str, Any]], str]:
        value, problem = self._transport.survey(["api", path, "--paginate", "--slurp"])
        if problem:
            return [], problem
        if not isinstance(value, list) or not all(isinstance(page, list) for page in value):
            return [], f"`api {path}` did not answer with a list of pages"
        items = [item for page in value for item in page]
        if not all(isinstance(item, dict) for item in items):
            return [], f"`api {path}` listed something that is not a JSON object"
        return items, ""

    def _pull_requests(self, spec: ForgeClass, since: str | None) -> ForgeRead:
        if since in self._change_requests:
            return self._change_requests[since]
        base = spec.endpoint.format(repository=self.repository, per_page=self._per_page)
        cutoff = ForgeSnapshot.moment(since) if since is not None else None
        items: list[dict[str, Any]] = []
        page = 1
        while True:
            path = f"{base}&page={page}"
            value, problem = self._transport.survey(["api", path])
            if problem:
                result = ForgeRead(spec.name, spec.native_class, problem=problem)
                break
            if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
                result = ForgeRead(
                    spec.name,
                    spec.native_class,
                    problem=f"`api {path}` did not answer with a list of JSON objects",
                )
                break
            fresh = [item for item in value if not self._older(item, cutoff)]
            items.extend(fresh)
            if len(fresh) < len(value) or len(value) < self._per_page:
                result = self._observed(spec, items, self._high_water(items))
                break
            page += 1
        self._change_requests[since] = result
        return result

    def _reviews(self, spec: ForgeClass, since: str | None) -> ForgeRead:
        pulls = self._pull_requests(ForgeClass.named("change-request"), since)
        if pulls.problem:
            return ForgeRead(
                spec.name,
                spec.native_class,
                problem=(
                    "the change requests these reviews belong to could not be listed: "
                    f"{pulls.problem}"
                ),
            )
        items: list[dict[str, Any]] = []
        for native_id, pull in pulls.observations:
            number = pull.get("number")
            if not isinstance(number, int) or isinstance(number, bool):
                return ForgeRead(
                    spec.name,
                    spec.native_class,
                    problem=f"change request {native_id} has no number to list its reviews by",
                )
            found, problem = self._listing(
                spec.endpoint.format(
                    repository=self.repository, number=number, per_page=self._per_page
                )
            )
            if problem:
                return ForgeRead(spec.name, spec.native_class, problem=problem)
            items.extend(found)
        return self._observed(spec, items, pulls.high_water)

    def _issues(self, spec: ForgeClass, since: str | None) -> ForgeRead:
        """The issue walk, once per moment: the issue class and every timeline share it."""
        if since not in self._issue_reads:
            self._issue_reads[since] = self._walk(spec, since)
        return self._issue_reads[since]

    def _timelines(self, spec: ForgeClass, since: str | None) -> ForgeRead:
        """Every timeline event of every issue walked since `since`, one call per issue.

        GitHub's issue listing holds pull requests too, so this covers change-request
        timelines as well. An event that does not update its issue is caught by the next
        full capture, not by a resume.
        """
        issues = self._issues(ForgeClass.named("issue"), since)
        if issues.problem:
            return ForgeRead(
                spec.name,
                spec.native_class,
                problem=(
                    f"the issues these timelines belong to could not be listed: {issues.problem}"
                ),
            )
        observations: list[Observation] = []
        for native_id, issue in issues.observations:
            number = issue.get("number")
            if not isinstance(number, int) or isinstance(number, bool):
                return ForgeRead(
                    spec.name,
                    spec.native_class,
                    problem=f"issue {native_id} has no number to list its timeline by",
                )
            events, problem = self._listing(
                spec.endpoint.format(
                    repository=self.repository, number=number, per_page=self._per_page
                )
            )
            if problem:
                return ForgeRead(spec.name, spec.native_class, problem=problem)
            for event in events:
                payload = self._redacted(event, spec.redact)
                observations.append((self._timeline_id(number, payload), payload))
        return ForgeRead(spec.name, spec.native_class, tuple(observations), issues.high_water)

    @staticmethod
    def _timeline_id(number: int, event: Mapping[str, Any]) -> str:
        """A timeline event's identity: its issue's number, its kind, then the forge's id for
        it, its commit sha, or, for the kinds GitHub gives neither, the digest of its content
        (taken after redaction, so no identity derives from an address)."""
        kind = event.get("event")
        for key in ("id", "sha"):
            value = event.get(key)
            if isinstance(value, (int, str)) and not isinstance(value, bool) and value != "":
                return f"{number}/{kind}/{value}"
        return f"{number}/{kind}/{ForgeSnapshot.digest(event)}"

    def _traffic(self, spec: ForgeClass) -> ForgeRead:
        """Views, clones, referrers and popular paths, each as GitHub serves it.

        GitHub keeps a rolling fourteen days and discards the rest, so only a capture on a
        schedule keeps them at all. Views and clones are kept whole, because their window
        totals cannot be rebuilt from the daily buckets. Reading them needs push permission.
        """
        base = spec.endpoint.format(repository=self.repository)
        observations: list[Observation] = []
        for name in ("views", "clones"):
            value, problem = self._object(f"{base}/{name}?per=day")
            if problem:
                return self._no_traffic(spec, problem)
            observations.append((name, value))
        for name, key in (("referrers", "referrer"), ("paths", "path")):
            path = f"{base}/popular/{name}"
            listed, problem = self._transport.survey(["api", path])
            if problem:
                return self._no_traffic(spec, problem)
            if not isinstance(listed, list) or not all(
                isinstance(item, dict) and isinstance(item.get(key), str) for item in listed
            ):
                return self._no_traffic(
                    spec, f"`api {path}` did not answer with a list of objects naming a `{key}`"
                )
            observations.extend((f"{key}:{item[key]}", item) for item in listed)
        return ForgeRead(spec.name, spec.native_class, tuple(observations))

    @staticmethod
    def _no_traffic(spec: ForgeClass, problem: str) -> ForgeRead:
        return ForgeRead(
            spec.name,
            spec.native_class,
            problem=f"could not read traffic (reading it needs push permission): {problem}",
        )

    def _workflow_runs(self, spec: ForgeClass, since: str | None) -> ForgeRead:
        """Actions runs, resumable by when they were created.

        A run still in progress when it is walked holds the class's cursor at its creation, so
        the resume after it finishes walks it again and records how it ended. A re-run of a run
        created before the resume point is caught by the next full capture.
        """
        path = spec.endpoint.format(repository=self.repository, per_page=self._per_page)
        if since is not None:
            path += f"&created=%3E%3D{since}"
        items, problem = self._wrapped(path, "workflow_runs")
        if problem:
            return ForgeRead(spec.name, spec.native_class, problem=problem)
        if since is not None and len(items) >= self._RUN_FILTER_CAP:
            return ForgeRead(
                spec.name,
                spec.native_class,
                problem=(
                    f"GitHub lists at most {self._RUN_FILTER_CAP} workflow runs for a `created`"
                    f" filter and the walk from {since} reached it, so it may be partial;"
                    " a full capture (no --since) reads every run"
                ),
            )
        read = self._observed(spec, items, self._high_water(items))
        if read.problem:
            return read
        return replace(read, hold=self._unfinished(items))

    @staticmethod
    def _unfinished(items: Iterable[Mapping[str, Any]]) -> str | None:
        """The creation of the earliest run not yet completed: a resume must walk from there."""
        moments: list[datetime] = []
        for item in items:
            created = item.get("created_at")
            if item.get("status") == "completed" or not isinstance(created, str):
                continue
            try:
                moments.append(ForgeSnapshot.moment(created))
            except ValueError:
                continue
        return ForgeSnapshot.stamp(min(moments)) if moments else None

    def _object(self, path: str) -> tuple[dict[str, Any], str]:
        """One JSON object the forge serves whole, or why it could not be read."""
        value, problem = self._transport.survey(["api", path])
        if problem:
            return {}, problem
        if not isinstance(value, dict):
            return {}, f"`api {path}` did not answer with a JSON object"
        return value, ""

    def _repository(self, spec: ForgeClass) -> ForgeRead:
        value, problem = self._object(spec.endpoint.format(repository=self.repository))
        if problem:
            return ForgeRead(spec.name, spec.native_class, problem=problem)
        return self._observed(spec, [value], None)

    def _wrapped(self, path: str, key: str) -> tuple[list[dict[str, Any]], str]:
        """Every page of a listing GitHub wraps in an object, its items under `key`."""
        value, problem = self._transport.survey(["api", path, "--paginate", "--slurp"])
        if problem:
            return [], problem
        if not isinstance(value, list) or not all(
            isinstance(page, dict) and isinstance(page.get(key), list) for page in value
        ):
            return [], f"`api {path}` did not answer with pages holding `{key}`"
        items = [item for page in value for item in page[key]]
        if not all(isinstance(item, dict) for item in items):
            return [], f"`api {path}` listed something that is not a JSON object"
        return items, ""

    def _for_heads(self, spec: ForgeClass, since: str | None, key: str | None) -> ForgeRead:
        """One class listed for the head commit of every change request walked since `since`.

        Bounded to those heads, so the walk stays proportional to the change requests a
        capture reads. A check re-run on a head whose change request did not change is
        caught by the next full capture, not by a resume.
        """
        pulls = self._pull_requests(ForgeClass.named("change-request"), since)
        if pulls.problem:
            return ForgeRead(
                spec.name,
                spec.native_class,
                problem=(
                    "the change requests whose head commits these belong to could not be"
                    f" listed: {pulls.problem}"
                ),
            )
        shas: list[str] = []
        for native_id, pull in pulls.observations:
            head = pull.get("head")
            sha = head.get("sha") if isinstance(head, dict) else None
            if not isinstance(sha, str) or not self._SHA.fullmatch(sha):
                return ForgeRead(
                    spec.name,
                    spec.native_class,
                    problem=(
                        f"change request {native_id} has no head commit sha to list its"
                        f" {spec.name} records by"
                    ),
                )
            if sha not in shas:
                shas.append(sha)
        items: list[dict[str, Any]] = []
        for sha in shas:
            path = spec.endpoint.format(
                repository=self.repository, sha=sha, per_page=self._per_page
            )
            found, problem = self._listing(path) if key is None else self._wrapped(path, key)
            if problem:
                return ForgeRead(spec.name, spec.native_class, problem=problem)
            items.extend(found)
        return self._observed(spec, items, pulls.high_water)

    def _rulesets(self, spec: ForgeClass) -> ForgeRead:
        """Every ruleset in full: the listing only names them, and only the ruleset holds its
        rules, conditions and (to an administrator) its bypass actors."""
        listed, problem = self._listing(
            spec.endpoint.format(repository=self.repository, per_page=self._per_page)
        )
        if problem:
            return ForgeRead(spec.name, spec.native_class, problem=problem)
        items: list[dict[str, Any]] = []
        for summary in listed:
            ruleset_id = summary.get("id")
            if not isinstance(ruleset_id, int) or isinstance(ruleset_id, bool):
                return ForgeRead(
                    spec.name,
                    spec.native_class,
                    problem=f"the forge listed a {spec.native_class} with no `id`",
                )
            detail, problem = self._object(
                f"repos/{self.repository}/rulesets/{ruleset_id}?includes_parents=true"
            )
            if problem:
                return ForgeRead(spec.name, spec.native_class, problem=problem)
            items.append(detail)
        return self._observed(spec, items, None)

    def _protections(self, spec: ForgeClass) -> ForgeRead:
        """Each protected branch's classic protection, named by its branch.

        Reading a protection needs administration permission. A token without it is a named
        could-not-look, never a branch recorded as unprotected. A branch GitHub says has no
        classic protection adds no record.
        """
        branches, problem = self._listing(
            spec.endpoint.format(repository=self.repository, per_page=self._per_page)
        )
        if problem:
            return ForgeRead(spec.name, spec.native_class, problem=problem)
        observations: list[Observation] = []
        for branch in branches:
            name = branch.get("name")
            if not isinstance(name, str) or not name:
                return ForgeRead(
                    spec.name,
                    spec.native_class,
                    problem="the forge listed a protected branch with no `name`",
                )
            protection, problem = self._object(
                f"repos/{self.repository}/branches/{quote(name, safe='')}/protection"
            )
            if self._UNPROTECTED in problem:
                continue
            if problem:
                return ForgeRead(
                    spec.name,
                    spec.native_class,
                    problem=(
                        f"could not read the protection of branch {name!r} (reading it needs"
                        f" administration permission): {problem}"
                    ),
                )
            observations.append((name, protection))
        return ForgeRead(spec.name, spec.native_class, tuple(observations))

    @staticmethod
    def _redacted(payload: Mapping[str, Any], paths: Sequence[str]) -> dict[str, Any]:
        """A copy of `payload` with the value at each dotted path replaced by the marker
        the family's redactors write.

        7.c's floor: a credential never reaches a record, and the redaction stays visible
        in it, because the key is kept and its value says what happened. A path that is
        absent, or whose value is null, is left as the forge sent it.
        """
        copied: dict[str, Any] = copy.deepcopy(dict(payload))
        for path in paths:
            *parents, leaf = path.split(".")
            node: Any = copied
            for key in parents:
                node = node.get(key) if isinstance(node, dict) else None
            if isinstance(node, dict) and node.get(leaf) is not None:
                node[leaf] = CredentialShapes.REDACTED
        return copied

    @staticmethod
    def _observed(
        spec: ForgeClass, items: Sequence[dict[str, Any]], high_water: str | None
    ) -> ForgeRead:
        observations: list[Observation] = []
        for item in items:
            native_id = item.get(spec.id_field)
            if (
                not isinstance(native_id, (int, str))
                or isinstance(native_id, bool)
                or native_id == ""
            ):
                return ForgeRead(
                    spec.name,
                    spec.native_class,
                    problem=f"the forge listed a {spec.native_class} with no `{spec.id_field}`",
                )
            observations.append((str(native_id), GithubForgeReader._redacted(item, spec.redact)))
        return ForgeRead(spec.name, spec.native_class, tuple(observations), high_water)

    @staticmethod
    def _updated(item: Mapping[str, Any]) -> datetime | None:
        value = item.get("updated_at")
        try:
            return ForgeSnapshot.moment(value) if isinstance(value, str) else None
        except ValueError:
            return None

    @classmethod
    def _older(cls, item: Mapping[str, Any], cutoff: datetime | None) -> bool:
        updated = cls._updated(item)
        return cutoff is not None and updated is not None and updated < cutoff

    @classmethod
    def _high_water(cls, items: Iterable[Mapping[str, Any]]) -> str | None:
        moments = [value for value in map(cls._updated, items) if value is not None]
        return ForgeSnapshot.stamp(max(moments)) if moments else None
