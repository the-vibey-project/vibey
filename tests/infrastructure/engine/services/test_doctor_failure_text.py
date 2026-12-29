# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a failed `<engine> doctor` is remembered as: the check that failed, not the preamble."""

from vibey.infrastructure.engine.services.doctor_failure_text import DoctorFailureText


def test_only_the_failing_checks_are_kept_even_past_the_length_limit() -> None:
    said = "\n".join(
        [f"  ✓ check-{i}: fine and long winded" for i in range(40)]
        + ["  ! mcp-servers: 3 configured", "  ✗ authentication: no credentials found"]
    )
    assert DoctorFailureText().of(said) == "authentication: no credentials found"


def test_several_failures_are_all_named() -> None:
    said = "  ✗ claude-cli: not found\n  ✗ authentication: no credentials found\n"
    assert DoctorFailureText().of(said) == (
        "claude-cli: not found; authentication: no credentials found"
    )


def test_output_without_check_marks_is_kept_and_cut_to_the_limit() -> None:
    assert DoctorFailureText().of("  boom  \n") == "boom"
    assert len(DoctorFailureText().of("x" * 900)) == 500
