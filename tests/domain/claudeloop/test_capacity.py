# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from vibey.domain.claudeloop.models.authentication_failed import AuthenticationFailed
from vibey.domain.claudeloop.models.available import Available
from vibey.domain.claudeloop.models.credits_exhausted import CreditsExhausted
from vibey.domain.claudeloop.models.window_exhausted import WindowExhausted
from vibey.domain.claudeloop.services.backend_misconfigured import BackendMisconfigured
from vibey.domain.claudeloop.services.capacity_support import CapacitySupport


def test_available_is_waitable_trivially_true():
    assert CapacitySupport.is_waitable(Available()) is True


def test_window_exhausted_is_waitable():
    assert CapacitySupport.is_waitable(WindowExhausted(rate_limit_type="five_hour")) is True


def test_credits_exhausted_is_waitable():
    assert CapacitySupport.is_waitable(CreditsExhausted()) is True


def test_authentication_failed_is_not_waitable():
    assert CapacitySupport.is_waitable(AuthenticationFailed(detail="bad key")) is False


def test_backend_misconfigured_is_not_waitable():
    """No clock pulls a model or starts a server: it needs a human."""
    assert CapacitySupport.is_waitable(BackendMisconfigured(reason="unreachable")) is False


def test_backend_misconfigured_describes_itself_with_the_cli_prefix():
    state = BackendMisconfigured(reason="model_not_found", detail="model 'x'\n  not found")
    assert state.describe() == "backend misconfigured (model_not_found): model 'x' not found"


def test_backend_misconfigured_without_detail():
    assert BackendMisconfigured(reason="unreachable").describe() == (
        "backend misconfigured (unreachable)"
    )
