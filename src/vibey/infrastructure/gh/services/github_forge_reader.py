# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any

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


class GithubForgeReader(GithubForgeReaderInterface, ForgeReaderInterface):
    """Read GitHub snapshot classes through the existing ``gh`` transport.

    This compatibility reader keeps the snapshot command's established wire contract while
    the forge-neutral adapter reader is adopted by callers one verb at a time. It remains
    behind ``ForgeReaderInterface``: the snapshot orchestration never depends on GitHub's
    response types.
    """

    forge = "github"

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

    def read(self, forge_class: str, since: str | None) -> ForgeRead:
        spec = ForgeClass.named(forge_class)
        if spec.name == "change-request":
            return self._pull_requests(spec, since)
        if spec.name == "review":
            return self._reviews(spec, since)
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
            observations.append((str(native_id), item))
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
