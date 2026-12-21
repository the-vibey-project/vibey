# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The family's one credential redactor: its engine, its catalogue, and a proof that every
shape each of the six former implementations knew still redacts (sub-doctrine 10.e)."""

from __future__ import annotations

import re

import pytest

from vibey.infrastructure.runners.services.credential_shape import CredentialShape
from vibey.infrastructure.runners.services.credential_shapes import CredentialShapes
from vibey.infrastructure.runners.services.interfaces.credential_shape_interface import (
    CredentialShapeInterface,
)
from vibey.infrastructure.runners.services.interfaces.secret_text_redactor_interface import (
    SecretTextRedactorInterface,
)
from vibey.infrastructure.runners.services.interfaces.structured_redactor_interface import (
    StructuredRedactorInterface,
)
from vibey.infrastructure.runners.services.run_cursor import RunCursor
from vibey.infrastructure.runners.services.secret_text_redactor import SecretTextRedactor
from vibey.infrastructure.runners.services.structured_redactor import StructuredRedactor

_DEFAULT = SecretTextRedactor()
_LOOSE = SecretTextRedactor(SecretTextRedactor.ALL_SHAPES)

# One secret per former implementation and shape. Built from parts so this file is not
# itself a hit for the repository's secret scan.
_FORMER_DEFAULT_SHAPES = {
    "ledger: openai key": "sk-" + "a" * 24,
    "ledger: aws access key id": "AKIA" + "A" * 16,
    "ledger: github personal token": "ghp_" + "b" * 36,
    "ledger: slack token": "xoxb-" + "1234567890-abcdefghij",
    "ledger: google api key": "AIza" + "c" * 35,
    "ledger: jwt": "eyJ" + "a" * 10 + "." + "b" * 10 + "." + "c" * 10,
    "ledger: bearer": "Bearer " + "d" * 20,
    "claudeloop: anthropic key with hyphens": "sk-ant-" + "api03-" + "e" * 30,
    "claudeloop: bearer with base64 padding": "bearer " + "Zm9vYmFyYmF6cXV4==",
    "claudeloop: bearer with path characters": "BEARER " + "ab+cd/ef~gh12345",
    "codexloop: openai project key": "sk-proj-" + "f_g-h" * 6,
    "skills: github fine-grained token": "github_pat_" + "g" * 30,
    "new: github oauth token": "gho_" + "h" * 36,
}


@pytest.mark.parametrize("secret", _FORMER_DEFAULT_SHAPES.values(), ids=_FORMER_DEFAULT_SHAPES)
def test_every_former_shape_is_still_redacted_by_the_default_catalogue(secret: str) -> None:
    assert _DEFAULT.redact(f"x {secret} y") == f"x {CredentialShapes.REDACTED} y"


_FORMER_LOOSE_SHAPES = {
    "codexloop: sk- run with hyphens and underscores": "sk-" + "a_b-" * 5,
    "claudeloop: a short bearer token": "Bearer short",
}


@pytest.mark.parametrize("secret", _FORMER_LOOSE_SHAPES.values(), ids=_FORMER_LOOSE_SHAPES)
def test_the_loose_shapes_keep_what_the_runner_logs_always_redacted(secret: str) -> None:
    assert _LOOSE.redact(f"x {secret} y") == f"x {CredentialShapes.REDACTED} y"
    assert _DEFAULT.redact(f"x {secret} y") == f"x {secret} y"  # free text is left alone


def test_default_shapes_do_not_redact_hyphenated_prose() -> None:
    prose = "ask-before-running-anything and a bearer of bad news"
    assert _DEFAULT.redact(prose) == prose


def test_a_clean_string_comes_back_as_the_same_object() -> None:
    text = "nothing to see here"
    assert _DEFAULT.redact(text) is text
    assert _DEFAULT.spans(text) == []


def test_a_secret_glued_to_another_and_one_hiding_inside_another_leave_no_byte() -> None:
    assert _DEFAULT.redact("Bearer sk-AAAAAAAAAAAAAAAA.rest") == CredentialShapes.REDACTED
    glued = "sk-" + "A" * 16 + "sk-" + "B" * 16
    assert _DEFAULT.redact(f"x {glued} y") == f"x {CredentialShapes.REDACTED} y"
    touching = "AKIA" + "A" * 16 + "AKIA" + "B" * 16
    assert _DEFAULT.redact(touching) == CredentialShapes.REDACTED + CredentialShapes.REDACTED
    assert _DEFAULT.spans(f"{touching}") == [(0, 20), (20, 40)]


def test_redaction_is_idempotent() -> None:
    once = _LOOSE.redact("x sk-" + "a" * 20 + " Bearer " + "b" * 12)
    assert _LOOSE.redact(once) == once


def test_a_custom_marker_replaces_each_span_and_is_checked_against_the_shapes() -> None:
    redactor = SecretTextRedactor(marker="***")
    assert redactor.redact("x sk-" + "a" * 16) == "x ***"
    with pytest.raises(ValueError, match="marker"):
        SecretTextRedactor((CredentialShape("XYZ", (("", "0-9", 1, None),)),), marker="XYZ1")


def test_the_engine_and_a_shape_satisfy_their_declared_seams() -> None:
    assert isinstance(_DEFAULT, SecretTextRedactorInterface)
    assert isinstance(SecretTextRedactor.DEFAULT_SHAPES[0], CredentialShapeInterface)


def test_the_engine_takes_its_shapes_as_configuration() -> None:
    needle = CredentialShape("needle", (("", "0-9", 2, 3),))
    redactor = SecretTextRedactor((needle,))
    assert redactor.redact("a needle12, needle7") == f"a {CredentialShapes.REDACTED}, needle7"
    assert (
        redactor.redact("needle12345") == f"{CredentialShapes.REDACTED}45"
    )  # a run is capped at its maximum
    assert SecretTextRedactor(()).redact("Bearer abcdefghijkl") == "Bearer abcdefghijkl"


@pytest.mark.parametrize(
    ("prefix", "segments", "complaint"),
    [
        ("a+", (("", "0-9", 1, None),), "bounded"),
        ("", (("", "0-9", 1, None),), "bounded"),
        ("x\\[", (("", "0-9", 1, None),), "bracket"),
        ("x[^a]", (("", "0-9", 1, None),), "bracket"),
        ("key", (("", "0-9\\]", 1, None),), "bracket"),
        ("key", (("", "0-9", 1, None), ("[", "a-z", 1, None)), "bracket"),
        ("key", (("", "0-9", -1, None),), "minimum"),
        ("key", (("", "0-9", 4, 3),), "maximum"),
        ("key", (("", "0-9.", 1, None), (".", "a-z", 1, None)), "separator"),
        ("key", (("", "a-z", 1, None), ("", "x-z0-9", 1, None)), "share"),
        ("key", (("", "\\s", 1, None), ("", "\\w", 1, None), ("", "a", 1, None)), "share"),
        ("RED", (("", "A-Z", 1, None),), "marker"),
    ],
)
def test_a_shape_the_matcher_cannot_honour_is_refused_when_it_is_made(
    prefix: str, segments: tuple[tuple[str, str, int, int | None], ...], complaint: str
) -> None:
    with pytest.raises(ValueError, match=complaint):
        CredentialShape(prefix, segments)


def test_every_catalogue_shape_passes_its_own_checks() -> None:
    for shape in SecretTextRedactor.ALL_SHAPES:
        assert CredentialShape(shape.prefix, shape.segments) == shape


def test_a_shape_needs_every_separator_and_every_run_minimum() -> None:
    jwt = "eyJ" + "a" * 10 + "." + "b" * 10 + "." + "c" * 10
    assert _DEFAULT.redact(jwt) == CredentialShapes.REDACTED
    assert _DEFAULT.redact(jwt.replace(".", "_", 1)) == jwt.replace(".", "_", 1)
    assert _DEFAULT.redact(jwt[:-1]) == jwt[:-1]


def test_a_cursor_reads_each_character_once() -> None:
    run = re.compile("[a-z]*")
    cursor = RunCursor("abc123def", run)
    assert cursor.end(0) == 3
    assert cursor.end(1) == 3  # inside the remembered run: free
    assert cursor.end(3) == 3  # an empty run
    assert cursor.end(6) == 9
    assert cursor.scanned == 3 + 0 + 3


def test_secret_keys_are_redacted_whole_and_text_is_scrubbed_at_any_depth() -> None:
    redactor = StructuredRedactor(_DEFAULT, "<x>")
    assert isinstance(redactor, StructuredRedactorInterface)
    data = {
        "X-Api-Key": "v",
        "note": "use sk-" + "a" * 16,
        "deep": [{"password": "p"}, ("Bearer " + "b" * 12, 3, None, True)],
    }
    assert redactor.redact(data) == {
        "X-Api-Key": "<x>",
        "note": f"use {CredentialShapes.REDACTED}",
        "deep": [{"password": "<x>"}, (CredentialShapes.REDACTED, 3, None, True)],
    }
    assert redactor.redact_string("sk-" + "a" * 16) == CredentialShapes.REDACTED


def test_a_sensitive_key_list_is_configuration() -> None:
    redactor = StructuredRedactor(_DEFAULT, "<x>", frozenset({"only_this"}))
    assert redactor.redact({"only_this": 1, "password": "kept"}) == {
        "only_this": "<x>",
        "password": "kept",
    }
