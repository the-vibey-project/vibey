# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Tests for ``vibey.infrastructure.bootstrap.services.exceptions``."""

from __future__ import annotations

from vibey.infrastructure.bootstrap.models.invalid_message_error import InvalidMessageError
from vibey.infrastructure.bootstrap.models.network_error import NetworkError
from vibey.infrastructure.bootstrap.models.oversized_attachment_error import (
    OversizedAttachmentError,
)
from vibey.infrastructure.bootstrap.models.rate_limit_error import RateLimitError
from vibey.infrastructure.bootstrap.models.transient_error import TransientError
from vibey.infrastructure.bootstrap.models.unrecoverable_error import UnrecoverableError
from vibey.infrastructure.bootstrap.models.zip_bomb_error import ZipBombError
from vibey.infrastructure.bootstrap.services.exceptions import Exceptions


def test_classifier_marks_unrecoverable() -> None:
    assert Exceptions.is_unrecoverable(InvalidMessageError("x"))
    assert Exceptions.is_unrecoverable(OversizedAttachmentError("x"))
    assert Exceptions.is_unrecoverable(ZipBombError("x"))


def test_classifier_marks_transient_as_recoverable() -> None:
    assert not Exceptions.is_unrecoverable(NetworkError("x"))
    assert not Exceptions.is_unrecoverable(RateLimitError("x"))


def test_classifier_marks_arbitrary_exception_as_recoverable() -> None:
    assert not Exceptions.is_unrecoverable(ValueError("x"))
    assert not Exceptions.is_unrecoverable(RuntimeError("x"))


def test_zip_bomb_inherits_oversized() -> None:
    assert issubclass(ZipBombError, OversizedAttachmentError)
    assert issubclass(ZipBombError, UnrecoverableError)


def test_transient_not_in_unrecoverable_tree() -> None:
    assert not issubclass(TransientError, UnrecoverableError)
    assert not issubclass(NetworkError, UnrecoverableError)


def test_register_unrecoverable_extends_tuple() -> None:
    class MyCustomBreakage(Exception):
        pass

    original = Exceptions.DEFAULT_UNRECOVERABLE_TYPES
    try:
        Exceptions.register_unrecoverable(MyCustomBreakage)
        assert Exceptions.is_unrecoverable(MyCustomBreakage("x"))
        assert MyCustomBreakage in Exceptions.DEFAULT_UNRECOVERABLE_TYPES
    finally:
        Exceptions.DEFAULT_UNRECOVERABLE_TYPES = original


def test_register_unrecoverable_idempotent() -> None:
    """Re-registering the same type shouldn't duplicate it in the tuple."""

    class MyType(Exception):
        pass

    original = Exceptions.DEFAULT_UNRECOVERABLE_TYPES
    try:
        Exceptions.register_unrecoverable(MyType)
        Exceptions.register_unrecoverable(MyType)
        count = sum(1 for t in Exceptions.DEFAULT_UNRECOVERABLE_TYPES if t is MyType)
        assert count == 1
    finally:
        Exceptions.DEFAULT_UNRECOVERABLE_TYPES = original
