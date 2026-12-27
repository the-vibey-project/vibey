# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

import json
from collections.abc import Mapping
from datetime import datetime
from uuid import UUID

from vibey.domain.engine.models.malformed_dispatch import MalformedDispatch
from vibey.domain.engine.services.interfaces.job_dispatch_codec_interface import (
    JobDispatchCodecInterface,
)
from vibey.domain.engine.services.job_dispatch import JobDispatch


class JobDispatchCodec(JobDispatchCodecInterface):
    def encode(self, dispatch: JobDispatch) -> dict[str, object]:
        return {
            "schema": JobDispatch.JOB_DISPATCH_SCHEMA,
            "job_id": str(dispatch.job_id),
            "project_id": str(dispatch.project_id),
            "dispatch_seq": dispatch.dispatch_seq,
            "kind": dispatch.kind,
            "not_before": dispatch.not_before.isoformat(),
        }

    def decode(self, raw: Mapping[str, object]) -> JobDispatch:
        if not isinstance(raw, Mapping):
            raise MalformedDispatch(f"a dispatch must be an object, got {type(raw).__name__}")
        if raw.get("schema") != JobDispatch.JOB_DISPATCH_SCHEMA:
            raise MalformedDispatch(
                f"a dispatch needs schema {JobDispatch.JOB_DISPATCH_SCHEMA!r}, got {raw.get('schema')!r}"
            )
        if set(raw) != JobDispatch._KEYS:
            missing = sorted(JobDispatch._KEYS - set(raw))
            extra = sorted(set(raw) - JobDispatch._KEYS)
            raise MalformedDispatch(
                f"a dispatch has exactly {sorted(JobDispatch._KEYS)}: missing {missing}, extra {extra}"
            )
        seq, kind = raw["dispatch_seq"], raw["kind"]
        if type(seq) is not int:
            raise MalformedDispatch(f"dispatch_seq must be an integer, got {seq!r}")
        if not isinstance(kind, str):
            raise MalformedDispatch(f"kind must be a string, got {kind!r}")
        try:
            return JobDispatch(
                job_id=UUID(self._text(raw, "job_id")),
                project_id=UUID(self._text(raw, "project_id")),
                dispatch_seq=seq,
                kind=kind,
                not_before=datetime.fromisoformat(self._text(raw, "not_before")),
            )
        except ValueError as exc:
            raise MalformedDispatch(str(exc)) from exc

    def to_bytes(self, dispatch: JobDispatch) -> bytes:
        return json.dumps(self.encode(dispatch), sort_keys=True).encode("utf-8")

    def from_bytes(self, data: bytes) -> JobDispatch:
        try:
            raw = json.loads(data.decode("utf-8"))
        except ValueError as exc:
            raise MalformedDispatch(f"a dispatch body is not JSON: {exc}") from exc
        return self.decode(raw)

    @staticmethod
    def _text(raw: Mapping[str, object], key: str) -> str:
        value = raw[key]
        if not isinstance(value, str):
            raise MalformedDispatch(f"{key} must be a string, got {value!r}")
        return value
