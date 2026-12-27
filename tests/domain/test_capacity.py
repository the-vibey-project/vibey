# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from datetime import UTC, datetime

from vibey.domain.engine.models.authentication_failed import AuthenticationFailed
from vibey.domain.engine.models.available import Available
from vibey.domain.engine.models.credits_exhausted import CreditsExhausted
from vibey.domain.engine.models.window_exhausted import WindowExhausted


def test_available_constructs() -> None:
    assert Available() == Available()
    assert not hasattr(Available(), "resets_at")


def test_window_exhausted_defaults() -> None:
    state = WindowExhausted()
    assert state.resets_at is None
    assert state.rate_limit_type is None


def test_window_exhausted_with_deadline() -> None:
    dt = datetime(2026, 1, 1, tzinfo=UTC)
    state = WindowExhausted(resets_at=dt, rate_limit_type="rpm")
    assert state.resets_at == dt


def test_credits_exhausted_has_no_resets_at_field() -> None:
    state = CreditsExhausted()
    assert not hasattr(state, "resets_at")
    assert "resets_at" not in CreditsExhausted.__slots__


def test_credits_exhausted_can_purchase_default() -> None:
    assert CreditsExhausted().can_purchase is True
    assert CreditsExhausted(can_purchase=False).can_purchase is False


def test_authentication_failed_carries_detail() -> None:
    state = AuthenticationFailed(detail="expired token")
    assert state.detail == "expired token"
