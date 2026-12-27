# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Redacting a surface request for the ledger and for a dead letter (ADR-0047 sections 8 and 9,
issue #910)."""

import base64
import hashlib
import json

import pytest
from hypothesis import given
from hypothesis import strategies as st

from vibey.domain.engine.models.operation_spec import OperationSpec
from vibey.domain.engine.models.param_kind import ParamKind
from vibey.domain.engine.models.redacted_args import RedactedArgs
from vibey.domain.engine.models.redaction import Redaction
from vibey.domain.engine.models.redaction_class import RedactionClass
from vibey.domain.engine.models.surface_name import SurfaceName
from vibey.domain.engine.services.interfaces.surface_request_redactor_interface import (
    SurfaceRequestRedactorInterface,
)
from vibey.domain.engine.services.surface_catalogue import SurfaceCatalogue
from vibey.domain.engine.services.surface_redaction import SurfaceRedaction
from vibey.domain.engine.services.surface_request_redactor import SurfaceRequestRedactor

R = SurfaceRequestRedactor()


def _sha(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def _b64(raw: bytes) -> dict[str, object]:
    return {"b64": base64.b64encode(raw).decode("ascii")}


def _spec(surface: SurfaceName, operation: str) -> OperationSpec:
    return SurfaceCatalogue.catalogue().get(surface, operation)


SET_SECRET = _spec(SurfaceName.SECRETS, "set_secret")
GET_SECRET = _spec(SurfaceName.SECRETS, "get_secret")
SEND_EMAIL = _spec(SurfaceName.EMAIL, "send_email")
UPLOAD = _spec(SurfaceName.FILES, "upload_file")
DOWNLOAD = _spec(SurfaceName.FILES, "download_file")


def test_secret_values_are_digested_everywhere() -> None:
    args = {"key": "db", "value": "hunter2"}
    expected = _sha("hunter2")
    for redacted in (R.for_ledger(SET_SECRET, args), R.for_dead_letter(SET_SECRET, args)):
        assert redacted.args == {"key": "db", "value": expected}
        assert redacted.redactions == (Redaction("args.value", RedactionClass.SENSITIVE),)
        assert redacted.retained is False
    assert expected == "sha256:" + hashlib.sha256(b"hunter2").hexdigest()


def test_personal_values_are_hidden_from_the_ledger_but_kept_for_requeue() -> None:
    args = {"to_addr": "a@b.c", "subject": "hi", "body": "private words"}
    ledger = R.for_ledger(SEND_EMAIL, args)
    assert ledger.args == {name: _sha(str(value)) for name, value in args.items()}
    assert [r.kind for r in ledger.redactions] == [RedactionClass.PERSONAL] * 3
    assert [r.path for r in ledger.redactions] == ["args.to_addr", "args.subject", "args.body"]
    assert ledger.retained is False
    dead = R.for_dead_letter(SEND_EMAIL, args)
    assert dict(dead.args) == args
    assert dead.redactions == ()
    assert dead.retained is True


def test_bytes_become_length_and_digest() -> None:
    raw = b"\x00binary\xff"
    args = {"remote_path": "/a", "content": _b64(raw)}
    summary = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    for redacted in (R.for_ledger(UPLOAD, args), R.for_dead_letter(UPLOAD, args)):
        assert redacted.args == {"remote_path": "/a", "content": summary}
        assert redacted.redactions == (Redaction("args.content", RedactionClass.BYTES),)
        assert redacted.retained is False


def test_a_malformed_bytes_value_is_digested_whole_never_passed_through() -> None:
    for bad in ({"b64": "!!"}, {"b64": 1}, "plain text", {"x": "y"}):
        redacted = R.for_ledger(UPLOAD, {"remote_path": "/a", "content": bad})
        assert redacted.args["content"] == R.digest(bad)
        assert redacted.redactions == (Redaction("args.content", RedactionClass.BYTES),)


def test_none_values_are_kept_and_not_listed() -> None:
    spec = next(
        s
        for s in SurfaceCatalogue.OPERATIONS
        if any(p.kind is ParamKind.OPTIONAL_INT for p in s.params)
    )
    args: dict[str, object] = {
        p.name: None if p.kind is ParamKind.OPTIONAL_INT else "x" for p in spec.params
    }
    name = next(p.name for p in spec.params if p.kind is ParamKind.OPTIONAL_INT)
    redacted = R.for_ledger(spec, args)
    assert redacted.args[name] is None
    assert f"args.{name}" not in [r.path for r in redacted.redactions]


def test_a_sensitive_none_is_kept() -> None:
    redacted = R.for_ledger(SET_SECRET, {"key": "k", "value": None})
    assert redacted.args["value"] is None
    assert redacted.redactions == ()
    assert redacted.retained is True


def test_results_are_redacted_for_the_ledger() -> None:
    value, redactions = R.result_for_ledger(GET_SECRET, "hunter2")
    assert value == _sha("hunter2")
    assert redactions == (Redaction("result", RedactionClass.SENSITIVE),)
    raw = b"file body"
    value, redactions = R.result_for_ledger(DOWNLOAD, _b64(raw))
    assert value == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    assert redactions == (Redaction("result", RedactionClass.BYTES),)
    assert R.result_for_ledger(GET_SECRET, None) == (None, ())
    plain = next(
        s for s in SurfaceCatalogue.OPERATIONS if not s.result_sensitive and s.result.value == "str"
    )
    assert R.result_for_ledger(plain, "visible") == ("visible", ())


def test_a_digest_of_a_non_string_is_of_its_canonical_json() -> None:
    assert R.digest({"a": 1}) == R.digest({"a": 1})
    assert R.digest({"a": 1}) != R.digest({"a": 2})
    assert R.digest(5).startswith("sha256:") and R.digest(5) != R.digest("5")


def test_request_digest_is_stable_and_sensitive_to_every_value() -> None:
    first = R.request_digest(SET_SECRET, {"key": "db", "value": "hunter2"})
    assert first == R.request_digest(SET_SECRET, {"value": "hunter2", "key": "db"})
    assert len(first) == 64 and not first.startswith("sha256:")
    assert first != R.request_digest(SET_SECRET, {"key": "db", "value": "hunter3"})
    assert first != R.request_digest(SET_SECRET, {"key": "dc", "value": "hunter2"})


@given(
    st.text(min_size=1, max_size=30),
    st.text(min_size=1, max_size=30),
    st.binary(min_size=1, max_size=40),
)
def test_no_plaintext_survives_ledger_redaction(secret: str, words: str, raw: bytes) -> None:
    secret, words = "ZZq-" + secret, "ZZq-" + words
    outputs = [
        R.for_ledger(SET_SECRET, {"key": "k", "value": secret}),
        R.for_ledger(SEND_EMAIL, {"to_addr": words, "subject": words, "body": words}),
        R.for_ledger(UPLOAD, {"remote_path": "/a", "content": _b64(raw)}),
    ]
    rendered = json.dumps(
        [(dict(o.args), [(r.path, r.kind.value) for r in o.redactions]) for o in outputs]
    )
    assert secret not in rendered and words not in rendered
    assert base64.b64encode(raw).decode("ascii") not in rendered
    assert secret not in str(R.result_for_ledger(GET_SECRET, secret))


def test_the_redacted_record_reports_retained() -> None:
    assert RedactedArgs({}, ()).retained is True
    assert RedactedArgs({}, (Redaction("args.x", RedactionClass.BYTES),)).retained is False


@pytest.mark.parametrize(
    "spec", SurfaceCatalogue.OPERATIONS, ids=lambda s: f"{s.surface.value}.{s.operation}"
)
def test_every_operation_redacts_without_error(spec: OperationSpec) -> None:
    samples: dict[ParamKind, object] = {
        ParamKind.STR: "x",
        ParamKind.OPTIONAL_STR: "x",
        ParamKind.OPTIONAL_INT: 3,
        ParamKind.BYTES: _b64(b"x"),
        ParamKind.MAPPING: {"a": 1},
    }
    args = {p.name: samples[p.kind] for p in spec.params}
    ledger, dead = R.for_ledger(spec, args), R.for_dead_letter(spec, args)
    assert set(ledger.args) == set(dead.args) == {p.name for p in spec.params}
    sensitive = {p.name for p in spec.params if p.sensitive}
    assert {r.path for r in ledger.redactions if r.kind is RedactionClass.SENSITIVE} == {
        f"args.{name}" for name in sensitive
    }
    assert len(R.request_digest(spec, args)) == 64


def test_redactor_satisfies_its_interface() -> None:
    assert isinstance(SurfaceRequestRedactor(), SurfaceRequestRedactorInterface)
    assert isinstance(SurfaceRedaction.surface_redactor(), SurfaceRequestRedactorInterface)
