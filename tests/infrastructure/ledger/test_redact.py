# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
import json
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from vibey.domain.engine.models.measured_outcome import MeasuredOutcome
from vibey.domain.engine.models.measured_subject import MeasuredSubject
from vibey.domain.engine.models.measurement import Measurement
from vibey.domain.engine.models.metric import Metric
from vibey.domain.engine.models.payload_redaction_class import PayloadRedactionClass
from vibey.domain.engine.models.private_detail_class import PrivateDetailClass
from vibey.domain.engine.models.reading import Reading
from vibey.domain.engine.models.subject_kind import SubjectKind
from vibey.domain.engine.services.interfaces.credential_redactor_interface import (
    CredentialRedactorInterface,
)
from vibey.domain.engine.services.ledger import Ledger
from vibey.domain.engine.services.measurement_codec import MeasurementCodec
from vibey.domain.engine.services.private_detail_patterns import PrivateDetailPatterns
from vibey.infrastructure.engine.services.credential_redactor import CredentialRedactor
from vibey.infrastructure.engine.services.engine_logging import EngineLogging
from vibey.infrastructure.engine.services.interfaces.payload_redactor_interface import (
    PayloadRedactorInterface,
)
from vibey.infrastructure.engine.services.payload_redactor import PayloadRedactor
from vibey.infrastructure.runners.services.credential_shape import CredentialShape
from vibey.infrastructure.runners.services.credential_shapes import CredentialShapes
from vibey.infrastructure.runners.services.interfaces.credential_shape_interface import (
    CredentialShapeInterface,
)
from vibey.infrastructure.runners.services.interfaces.secret_text_redactor_interface import (
    SecretTextRedactorInterface,
)
from vibey.infrastructure.runners.services.secret_text_redactor import SecretTextRedactor


def _values(
    payload: dict[str, object], redactor: PayloadRedactorInterface | None = None
) -> dict[str, object]:
    """The redacted payload without its record, for the tests that are about the values."""
    redact = CredentialRedactor.redact_payload if redactor is None else redactor.redact
    return {key: value for key, value in redact(payload).items() if key != "_redactions"}


def _record(payload: dict[str, object]) -> list[tuple[str, str]]:
    entries = CredentialRedactor.redact_payload(payload).get("_redactions", [])
    assert isinstance(entries, list)
    assert all(set(entry) == {"path", "class"} for entry in entries)
    return [(entry["path"], entry["class"]) for entry in entries]


def test_sensitive_key_name_is_redacted_regardless_of_value() -> None:
    payload = {"api_key": "anything", "note": "fine"}
    result = CredentialRedactor.redact_payload(payload)
    assert result["api_key"] == CredentialShapes.REDACTED
    assert result["note"] == "fine"


def test_openai_style_secret_key_is_redacted_in_free_text() -> None:
    payload = {"text": "use sk-abcdefghijklmnopqrstuvwx to authenticate"}
    result = CredentialRedactor.redact_payload(payload)
    assert "sk-abcdefghijklmnopqrstuvwx" not in result["text"]
    assert CredentialShapes.REDACTED in result["text"]


def test_aws_access_key_id_is_redacted() -> None:
    payload = {"text": "key is AKIAABCDEFGHIJKLMNOP"}
    result = CredentialRedactor.redact_payload(payload)
    assert "AKIAABCDEFGHIJKLMNOP" not in result["text"]


def test_github_token_is_redacted() -> None:
    payload = {"text": "ghp_" + "a" * 40}
    result = CredentialRedactor.redact_payload(payload)
    assert "ghp_" + "a" * 40 not in result["text"]


def test_slack_token_is_redacted() -> None:
    payload = {"text": "xoxb-1234567890-abcdefghij"}
    result = CredentialRedactor.redact_payload(payload)
    assert "xoxb-1234567890-abcdefghij" not in result["text"]


def test_bearer_token_is_redacted() -> None:
    payload = {"header": "Authorization: Bearer abcdefghij1234567890"}
    result = CredentialRedactor.redact_payload(payload)
    assert "abcdefghij1234567890" not in result["header"]


def test_a_bearer_token_that_opens_like_an_openai_key_is_replaced_whole() -> None:
    # The Hypothesis counterexample to the planted-secret property (#1886): the `sk-` pattern
    # used to run first and leave "Bearer [REDACTED]", after which the Bearer pattern could
    # no longer match, so the scheme word and anything past the `sk-` run stayed behind.
    text = "Bearer sk-" + "0" * 37 + " "
    assert _values({"t": text}) == {"t": f"{CredentialShapes.REDACTED} "}


@pytest.mark.parametrize(
    "secret",
    [
        "Bearer sk-AAAAAAAAAAAAAAAA.tokenpart2",
        "Bearer AKIA0000000000000000moresecret",
        "Bearer eyJaaaaaaaaaa.bbbbbbbbbb.cccccccccc.dddd",
        "xoxb-abc-sk-AAAAAAAAAAAAAAAA-tail",
        "eyJaaaaaaaaaa.sk-AAAAAAAAAAAAAAAA.cccccccccc",
        "AIza" + "a" * 8 + "sk-" + "B" * 16 + "c" * 8,
    ],
)
def test_no_byte_of_a_secret_survives_a_shorter_pattern_matching_inside_it(secret: str) -> None:
    # Each credential holds a shorter vendor shape inside it. Replacing the shorter match
    # first used to break the longer pattern's match, so the bytes past it survived.
    assert _values({"t": f"x {secret} y"}) == {"t": f"x {CredentialShapes.REDACTED} y"}


@pytest.mark.parametrize(
    "glued",
    [
        "sk-" + "A" * 16 + "sk-" + "B" * 16,
        "ghp_" + "a" * 36 + "ghp_" + "b" * 36,
        "AIza" + "x" * 31 + "AKIA" + "AKIA" + "C" * 16,
        "Bearer abcdefghijBearer klmnopqrstuv",
    ],
)
def test_a_secret_glued_to_the_one_before_it_is_redacted_to_its_last_byte(glued: str) -> None:
    # The second credential's prefix starts inside the first one's match, so scanning on
    # from where that match ended skipped it, and its body survived whole.
    assert _values({"t": f"x {glued} y"}) == {"t": f"x {CredentialShapes.REDACTED} y"}


def test_secrets_that_only_touch_are_still_replaced_one_by_one() -> None:
    text = "AKIA" + "A" * 16 + "AKIA" + "B" * 16
    assert _values({"t": text}) == {"t": CredentialShapes.REDACTED + CredentialShapes.REDACTED}


def test_the_secret_text_redactor_takes_its_shapes_as_configuration() -> None:
    needle = CredentialShape("needle", (("", "0-9", 2, 3),))
    redactor = SecretTextRedactor((needle,))
    assert isinstance(redactor, SecretTextRedactorInterface)
    assert isinstance(needle, CredentialShapeInterface)
    key = "sk-" + "A" * 16
    assert (
        redactor.redact(f"a needle12, needle7, {key}")
        == f"a {CredentialShapes.REDACTED}, needle7, {key}"
    )
    assert (
        redactor.redact("needle12345") == f"{CredentialShapes.REDACTED}45"
    )  # a run is capped at its maximum
    assert SecretTextRedactor(()).redact("Bearer abcdefghijkl") == "Bearer abcdefghijkl"
    assert (
        SecretTextRedactor().redact(f"a needle12, {key}")
        == f"a needle12, {CredentialShapes.REDACTED}"
    )
    assert SecretTextRedactor().spans(f"{key} and {key}{key}") == [(0, 19), (24, 62)]


@pytest.mark.parametrize(
    ("prefix", "segments", "complaint"),
    [
        ("a+", (("", "0-9", 1, None),), "bounded"),
        ("(sk)-", (("", "0-9", 1, None),), "bounded"),
        ("sk|ak", (("", "0-9", 1, None),), "bounded"),
        ("", (("", "0-9", 1, None),), "bounded"),
        ("x\\[", (("", "0-9", 1, None),), "bracket"),
        ("x[^a]", (("", "0-9", 1, None),), "bracket"),
        ("key", (("", "0-9\\]", 1, None),), "bracket"),
        ("key", (("", "0-9", 1, None), ("[", "a-z", 1, None)), "bracket"),
        ("key", (("", "0-9", -1, None),), "minimum"),
        ("key", (("", "0-9", 4, 3),), "maximum"),
        ("key", (("", "0-9.", 1, None), (".", "a-z", 1, None)), "separator"),
        ("key", (("", "a-z", 1, None), ("", "x-z0-9", 1, None)), "share"),
        # `\s` and `\w` are disjoint over every code point; then `\w` and `a` share one.
        ("key", (("", "\\s", 1, None), ("", "\\w", 1, None), ("", "a", 1, None)), "share"),
        ("RED", (("", "A-Z", 1, None),), "marker"),
    ],
)
def test_a_shape_the_matcher_cannot_honour_is_refused_when_it_is_made(
    prefix: str, segments: tuple[tuple[str, str, int, int | None], ...], complaint: str
) -> None:
    with pytest.raises(ValueError, match=complaint):
        CredentialShape(prefix, segments)


def test_every_default_shape_passes_its_own_checks() -> None:
    for shape in SecretTextRedactor.DEFAULT_SHAPES:
        assert CredentialShape(shape.prefix, shape.segments) == shape


def test_a_shape_needs_every_separator_and_every_run_minimum() -> None:
    jwt = "eyJ" + "a" * 10 + "." + "b" * 10 + "." + "c" * 10
    assert _values({"t": jwt}) == {"t": CredentialShapes.REDACTED}
    assert CredentialRedactor.redact_payload({"t": jwt.replace(".", "_", 1)}) == {
        "t": jwt.replace(".", "_", 1)
    }
    assert CredentialRedactor.redact_payload({"t": jwt[:-1]}) == {"t": jwt[:-1]}


def test_nested_mapping_is_redacted() -> None:
    payload = {"outer": {"password": "hunter2", "safe": "ok"}}
    result = CredentialRedactor.redact_payload(payload)
    assert result["outer"]["password"] == CredentialShapes.REDACTED
    assert result["outer"]["safe"] == "ok"


def test_list_of_strings_is_redacted() -> None:
    payload = {"lines": ["clean line", "token is sk-" + "x" * 20]}
    result = CredentialRedactor.redact_payload(payload)
    assert result["lines"][0] == "clean line"
    assert "sk-" + "x" * 20 not in result["lines"][1]


def test_non_string_values_pass_through_unchanged() -> None:
    payload = {"count": 5, "ok": True, "ratio": 1.5, "nothing": None}
    result = CredentialRedactor.redact_payload(payload)
    assert result == payload


def test_clean_payload_is_unchanged() -> None:
    payload = {"summary": "added the outbox table", "cost_usd": 0.01}
    assert CredentialRedactor.redact_payload(payload) == payload
    assert CredentialRedactor.contains_secret(payload) is False


def test_contains_secret_detects_a_planted_secret() -> None:
    payload = {"detail": "sk-" + "y" * 20}
    assert CredentialRedactor.contains_secret(payload) is True


def test_the_credential_redactor_is_redact_payload_behind_the_policys_seam() -> None:
    payload = {"note": "use sk-abcdefghijklmnopqrstuvwx", "token": "t"}
    assert isinstance(CredentialRedactor.credential_redactor(), CredentialRedactorInterface)
    assert CredentialRedactor().redact(payload) == CredentialRedactor.redact_payload(payload)
    assert CredentialRedactor.credential_redactor().redact(payload) == {
        "note": f"use {CredentialShapes.REDACTED}",
        "token": CredentialShapes.REDACTED,
        "_redactions": [
            {"path": "/note", "class": "credential-value"},
            {"path": "/token", "class": "credential-key"},
        ],
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("mail jane.doe@example.org", "mail [REDACTED]"),
        ("call (415) 555-0132", "call [REDACTED]"),
        ("at 1600 Pennsylvania Avenue", "at [REDACTED]"),
    ],
)
def test_a_private_detail_in_free_text_is_redacted(text: str, expected: str) -> None:
    assert _values({"t": text}) == {"t": expected}


def test_a_private_detail_key_is_redacted_whatever_its_value() -> None:
    payload = {"author_email": "a@b.co", "phone_number": 4155550132, "home_address": {"l": "x"}}
    assert _values(payload) == {
        "author_email": CredentialShapes.REDACTED,
        "phone_number": CredentialShapes.REDACTED,
        "home_address": CredentialShapes.REDACTED,
    }


def test_a_noreply_address_is_kept_unless_the_patterns_say_otherwise() -> None:
    payload = {"t": "from noreply@anthropic.com"}
    assert CredentialRedactor.redact_payload(payload) == payload
    strict = PayloadRedactor(private_details=PrivateDetailPatterns(public_addresses=()))
    assert _values(payload, strict) == {"t": "from [REDACTED]"}


def test_credentials_and_private_details_in_one_string_are_both_redacted() -> None:
    payload = {"t": "sk-" + "a" * 20 + " jane@example.org"}
    assert _values(payload) == {"t": "[REDACTED] [REDACTED]"}


def test_private_details_nested_in_lists_and_mappings_are_redacted() -> None:
    payload = {"a": [{"b": ("jane@example.org", 7)}]}
    redacted = CredentialRedactor.redact_payload(payload)
    assert redacted == {
        "a": [{"b": [CredentialShapes.REDACTED, 7]}],
        "_redactions": [{"path": "/a/0/b/0", "class": "email"}],
    }
    assert CredentialRedactor.redact_payload(redacted) == redacted
    assert CredentialRedactor.contains_secret(payload) is True


def test_the_log_processor_redacts_private_details() -> None:
    out = EngineLogging._redact_processor(None, "info", {"event": "x", "who": "jane@example.org"})
    assert out["who"] == CredentialShapes.REDACTED


def test_the_payload_redactor_satisfies_its_interface() -> None:
    assert isinstance(PayloadRedactor.payload_redactor(), PayloadRedactorInterface)


# -- the record of what was redacted (7.c, #637) -------------------------------

_SECRET = "sk-" + "a" * 20
_ISSUE_PAYLOAD: dict[str, object] = {
    "note": f"use {_SECRET}",
    "outer": {"password": "p", "who": ["x", "mail jane@example.org"]},
}
_RECORDED: tuple[dict[str, object], ...] = (
    _ISSUE_PAYLOAD,
    {"a/b": {"c~d": "jane@example.org"}},
    {"t": "call +14155550132 or jane@example.org"},
    {"phone": 4155550132, "token": "t", "k": ("jane@example.org",)},
    {"jane@example.org": "password is here", "password": "x"},
    {"deep": {"_redactions": "jane@example.org"}},
    {"_redactions": "jane@example.org"},
)


def test_a_clean_payload_gets_no_redaction_record() -> None:
    assert CredentialRedactor.redact_payload({"summary": "clean"}) == {"summary": "clean"}


def test_each_redaction_is_recorded_with_its_json_pointer_and_class() -> None:
    assert _record(_ISSUE_PAYLOAD) == [
        ("/note", "credential-value"),
        ("/outer/password", "credential-key"),
        ("/outer/who/1", "email"),
    ]


def test_json_pointer_escapes_slash_and_tilde() -> None:
    assert _record({"a/b": {"c~d": "jane@example.org"}}) == [("/a~1b/c~0d", "email")]


def test_two_classes_in_one_string_record_two_entries_in_order() -> None:
    payload = {"t": "call +14155550132 or jane@example.org"}
    assert _record(payload) == [("/t", "phone"), ("/t", "email")]


def test_a_private_detail_key_is_recorded_as_its_own_class() -> None:
    assert _record({"home_address": "1 Elm"}) == [("/home_address", "private-detail-key")]


def test_a_credential_key_wins_over_a_private_detail_key() -> None:
    # No real key matches both anchored name lists, so a catalogue that calls every key
    # private stands in for one that does.
    class EveryKey(PrivateDetailPatterns):
        def is_private_key(self, key: str) -> bool:
            return True

    redacted = PayloadRedactor(private_details=EveryKey()).redact({"token": "t"})
    assert redacted["_redactions"] == [{"path": "/token", "class": "credential-key"}]


@pytest.mark.parametrize("payload", _RECORDED)
def test_redaction_with_its_record_is_idempotent(payload: dict[str, object]) -> None:
    once = CredentialRedactor.redact_payload(payload)
    assert CredentialRedactor.redact_payload(once) == once
    assert CredentialRedactor.contains_secret(payload) is True


def test_a_value_that_already_holds_the_marker_is_not_a_new_redaction() -> None:
    payload: dict[str, object] = {"password": CredentialShapes.REDACTED}
    assert CredentialRedactor.redact_payload(payload) == payload
    assert CredentialRedactor.contains_secret(payload) is False


@pytest.mark.parametrize("payload", [_ISSUE_PAYLOAD, {"l": [{"m": [_SECRET]}]}])
def test_the_record_never_holds_a_redacted_value(payload: dict[str, object]) -> None:
    text = json.dumps(CredentialRedactor.redact_payload(payload))
    assert "jane@example.org" not in text
    assert _SECRET not in text


@pytest.mark.parametrize("key", [_SECRET, "jane@example.org"])
def test_a_secret_or_private_key_never_appears_in_a_recorded_path(key: str) -> None:
    redacted = CredentialRedactor.redact_payload({key: {"password": "p"}})
    assert redacted["_redactions"] == [{"path": "/[REDACTED]/password", "class": "credential-key"}]


def test_the_record_is_inside_the_digested_payload() -> None:
    redacted = CredentialRedactor.redact_payload(_ISSUE_PAYLOAD)
    without = {key: value for key, value in redacted.items() if key != "_redactions"}
    assert Ledger.digest_event(redacted) != Ledger.digest_event(without)


def test_a_nested_redactions_key_is_walked_like_any_other_key() -> None:
    redacted = CredentialRedactor.redact_payload({"deep": {"_redactions": "jane@example.org"}})
    assert redacted["deep"] == {"_redactions": CredentialShapes.REDACTED}
    assert redacted["_redactions"] == [{"path": "/deep/_redactions", "class": "email"}]


def test_a_valid_prior_record_is_kept_first() -> None:
    prior = [{"path": "/old", "class": "email"}]
    redacted = CredentialRedactor.redact_payload({"_redactions": prior, "token": "t"})
    assert redacted["_redactions"] == [*prior, {"path": "/token", "class": "credential-key"}]
    assert CredentialRedactor.redact_payload({"_redactions": prior}) == {"_redactions": prior}


@pytest.mark.parametrize(
    "untrusted",
    [
        "jane@example.org",
        {"path": "/a", "class": "email"},
        ["jane@example.org"],
        [{"path": "/a", "class": "email", "value": "jane@example.org"}],
        [{"path": "/a", "class": "jane@example.org"}],
        [{"path": 3, "class": "email"}],
    ],
)
def test_a_malformed_prior_record_is_dropped_and_recorded(untrusted: object) -> None:
    redacted = CredentialRedactor.redact_payload({"_redactions": untrusted})
    assert redacted == {"_redactions": [{"path": "/_redactions", "class": "credential-key"}]}


def test_a_secret_in_a_prior_path_is_scrubbed() -> None:
    prior = [{"path": f"/{_SECRET}/x", "class": "email"}]
    redacted = CredentialRedactor.redact_payload({"_redactions": prior})
    assert redacted == {"_redactions": [{"path": "/[REDACTED]/x", "class": "email"}]}


def test_redaction_classes_share_the_private_detail_values() -> None:
    assert [
        PayloadRedactionClass.EMAIL.value,
        PayloadRedactionClass.PHONE.value,
        PayloadRedactionClass.STREET_ADDRESS.value,
    ] == [member.value for member in PrivateDetailClass]


def test_a_turns_token_counts_are_kept_because_they_are_counts() -> None:
    payload = {"input_tokens": 1200, "output_tokens": 30}

    assert CredentialRedactor.redact_payload(payload) == payload


@pytest.mark.parametrize("name", ["input_tokens", "output_tokens", "tokens_per_second"])
def test_a_measured_token_figure_is_kept_as_a_whole_number_or_not(name: str) -> None:
    payload = {"readings": {name: 1200.0}, name: 37.5}

    assert CredentialRedactor.redact_payload(payload) == payload


@pytest.mark.parametrize("value", [float("nan"), float("inf"), False, None, {"a": 1}])
def test_a_token_figure_that_is_not_a_finite_number_is_redacted(value: object) -> None:
    redacted = CredentialRedactor.redact_payload({"tokens_per_second": value})

    assert redacted["tokens_per_second"] == CredentialShapes.REDACTED


def test_a_measurement_survives_redaction_on_its_way_into_the_ledger() -> None:
    codec, at = MeasurementCodec(), datetime(2027, 1, 1, tzinfo=UTC)
    measured = Measurement(
        measurement_id=uuid4(),
        subject=MeasuredSubject(SubjectKind.LOOP, "claudeloop"),
        outcome=MeasuredOutcome.OK,
        started_at=at,
        ended_at=at,
        readings=(
            Reading(Metric.INPUT_TOKENS, 1200),
            Reading(Metric.OUTPUT_TOKENS, 34),
            Reading(Metric.TOKENS_PER_SECOND, 17.5),
        ),
    )

    stored = json.loads(json.dumps(CredentialRedactor.redact_payload(codec.encode(measured))))

    assert codec.decode(stored) == measured


def test_only_a_number_under_a_token_count_name_is_kept() -> None:
    payload = {"input_tokens": "hunter2", "output_tokens": True, "auth_tokens": 1234}

    redacted = CredentialRedactor.redact_payload(payload)
    del redacted["_redactions"]

    assert set(redacted.values()) == {CredentialShapes.REDACTED}
