# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

from dataclasses import dataclass

from vibey.infrastructure.gh.models.social_signal_entry import SocialSignalEntry
from vibey.infrastructure.gh.services.interfaces.social_signals_config_interface import (
    SocialSignalsConfigInterface,
)


@dataclass(frozen=True)
class SocialSignalsConfig(SocialSignalsConfigInterface):
    """The social-signals surface (sub-doctrine 4.a): opt-in, forever available.

    Off by default and enabled per repository — but the FEATURE is permanently
    available, at all times and in all places, as the sub-doctrine demands. Every
    rendered signal is 100% authentic and from a real human agent (a person, or an
    institution of persons such as a government); never from a machine.
    """

    enabled: bool = False
    heading: str = "Real people, real words"
    # The 4.a amendment: authenticity is re-verified, never remembered. An
    # attestation older than this blocks the check until a human re-verifies and
    # re-dates it. Zero would mean attestations never age; validation refuses it.
    max_attestation_age_days: int = 365
    entries: tuple[SocialSignalEntry, ...] = ()

    def validate(self) -> None:
        from vibey.infrastructure.gh.services.infrastructure_gh_config import InfrastructureGhConfig

        if not self.enabled:
            return
        if self.max_attestation_age_days <= 0:
            raise ValueError(
                "social_signals.max_attestation_age_days must be positive: the 4.a"
                " amendment forbids attestations that never age — authenticity is"
                " re-verified, never remembered"
            )
        import datetime

        for i, e in enumerate(self.entries):
            where = f"social_signals.entries[{i}]"
            if e.revoked:
                if e.human_attested:
                    raise ValueError(
                        f"{where}: revoked and attested cannot coexist — a signal"
                        " discovered inauthentic is removed permanently and can never"
                        " be re-attested, no exceptions ever (4.a amendment)"
                    )
                continue
            if e.kind not in InfrastructureGhConfig.SOCIAL_SIGNAL_KINDS:
                raise ValueError(
                    f"{where}: unknown kind {e.kind!r}; one of {InfrastructureGhConfig.SOCIAL_SIGNAL_KINDS}"
                )
            if not e.agent.strip():
                raise ValueError(f"{where}: every signal names its real human agent")
            if not e.source.startswith("https://"):
                raise ValueError(f"{where}: source must be an https provenance link")
            if not e.human_attested:
                raise ValueError(
                    f"{where}: human_attested = true is the operator's own attestation that"
                    " this signal is genuine and from a real human agent, never a machine —"
                    " an entry without it does not render (sub-doctrine 4.a)"
                )
            try:
                attested = datetime.date.fromisoformat(e.attested_on)
            except ValueError:
                raise ValueError(
                    f"{where}: attested_on must be the ISO date the human last verified"
                    " this signal — a claim without a date cannot age, and every"
                    " authenticity claim must age (4.a amendment)"
                ) from None
            age = (datetime.datetime.now(datetime.UTC).date() - attested).days
            if age > self.max_attestation_age_days:
                raise ValueError(
                    f"{where}: attestation is {age} days old, past"
                    f" max_attestation_age_days={self.max_attestation_age_days} —"
                    " a past-authentic signal is never assumed presently authentic;"
                    " re-verify and re-date attested_on (4.a amendment)"
                )
        if self.entries == ():
            raise ValueError("social_signals.enabled with no entries renders nothing honest")
