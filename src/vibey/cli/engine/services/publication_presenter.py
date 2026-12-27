# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from pathlib import Path

from vibey.application.engine.models.ledger_shard import LedgerShard
from vibey.application.engine.models.ledger_site_plan import (
    LedgerSitePlan,
)
from vibey.application.engine.models.shard_header import ShardHeader
from vibey.cli.engine.services.interfaces.publication_presenter_interface import (
    PublicationPresenterInterface,
)
from vibey.domain.engine.models.withheld_reason import WithheldReason


class PublicationPresenter(PublicationPresenterInterface):
    """Says what was published and what was withheld, in lines a person reads."""

    def exported(self, shard: LedgerShard, out: Path) -> list[str]:
        header = shard.header
        return [
            f"exported {header.published_count} of {header.ledger_event_count} ledger "
            f"event(s) of project {header.project_name} ({header.project_id}) to {out}",
            *self._withheld(header),
            self._chain(header),
        ]

    def built(self, plan: LedgerSitePlan, out: Path) -> list[str]:
        header = plan.shard.header
        return [
            f"built the JSON surface of project {header.project_name} ({header.project_id}) "
            f"in {out}: {header.published_count} record document(s), an index and a manifest",
            *self._withheld(header),
        ]

    @staticmethod
    def _withheld(header: ShardHeader) -> list[str]:
        count = header.events_withheld
        reasons = ", ".join(
            f"{header.withheld.get(reason, 0)} {reason.value.replace('_', ' ')}"
            for reason in WithheldReason
        )
        trimmed = header.trimmed
        return [
            f"{count} event{'' if count == 1 else 's'} withheld by policy ({reasons})",
            f"from published records: {trimmed.fields} field(s) withheld, {trimmed.paths} "
            f"absolute path(s) and {trimmed.emails} email address(es) stripped, "
            f"{trimmed.credentials} record(s) with a credential redacted",
        ]

    @staticmethod
    def _chain(header: ShardHeader) -> str:
        where = (
            "at genesis (the ledger is empty)"
            if header.ledger_last_seq is None
            else f"at seq {header.ledger_last_seq}"
        )
        if header.chain_findings:
            return (
                f"chain head {header.chain_head} {where}: the ledger's chain walk found "
                f"{header.chain_findings} disagreement(s), so the head is published unverified"
            )
        return f"chain head {header.chain_head} {where}, verified"
