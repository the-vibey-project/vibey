# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from vibey.infrastructure.gh.repositories.estimate_ledger import EstimateLedger
from vibey.infrastructure.gh.services.interfaces.delivery_estimate_ledger_interface import (
    DeliveryEstimateLedgerInterface,
)
from vibey.infrastructure.gh.services.interfaces.delivery_forecast_interface import (
    DeliveryForecastInterface,
)


class DeliveryEstimateLedger(DeliveryEstimateLedgerInterface):
    """Reads, appends and renders the repository's forecast ledger."""

    def read(self, path: Path) -> tuple[Mapping[str, object], ...]:
        return tuple(
            cast(Mapping[str, object], record["payload"]) for record in self._records(path)
        )

    def record(self, forecast: DeliveryForecastInterface, path: Path) -> bool:
        records = self._records(path)
        payload = dict(forecast.event_payload())
        input_digest = EstimateLedger._digest(
            {key: value for key, value in payload.items() if key != "recorded_at"}
        )
        if any(self._input_digest(record) == input_digest for record in records):
            return False
        previous = records[-1] if records else None
        seq = 1 if previous is None else self._integer(previous.get("seq"), "seq") + 1
        previous_digest = (
            EstimateLedger._text(previous.get("digest"), "digest")
            if previous
            else EstimateLedger._GENESIS
        )
        envelope: dict[str, object] = {
            "format": EstimateLedger.DELIVERY_ESTIMATE_LEDGER_FORMAT,
            "seq": seq,
            "kind": "DeliveryEstimateRecorded",
            "produced_at": forecast.recorded_at,
            "source_fingerprint": forecast.source_fingerprint,
            "input_digest": input_digest,
            "previous_digest": previous_digest,
            "payload": payload,
        }
        envelope["digest"] = EstimateLedger._digest(envelope)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(envelope, sort_keys=True, separators=(",", ":")) + "\n")
        return True

    def write_report(
        self, forecast: DeliveryForecastInterface, path: Path, predictions: str | None = None
    ) -> None:
        document = [
            "# Continuous delivery estimate",
            "",
            (
                "This page is a generated, append-only-ledger-backed forecast. Re-run "
                "`vibey-gh forecast` after changes to refresh it."
            ),
            "",
            f"- Recorded at: `{forecast.recorded_at}`",
            f"- Source fingerprint: `{forecast.source_fingerprint}`",
            "",
            "## Current estimate",
            "",
            *[
                f"- {line.removeprefix('vibey-gh forecast: ')}"
                for line in forecast.published_lines()
            ],
            "",
            *(
                []
                if predictions is None
                else ["## Feasibility predictions", "", f"- {predictions}", ""]
            ),
            "## Full machine-readable record",
            "",
            "```json",
            json.dumps(forecast.event_payload(), indent=2, sort_keys=True),
            "```",
            "",
        ]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(document), encoding="utf-8")

    def _records(self, path: Path) -> tuple[Mapping[str, object], ...]:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return ()
        except OSError as exc:
            raise ValueError(f"cannot read estimate ledger {path}: {exc}") from exc
        records: list[Mapping[str, object]] = []
        expected_previous = EstimateLedger._GENESIS
        expected_seq = 1
        for number, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"estimate ledger line {number} is not JSON: {exc.msg}") from exc
            if not isinstance(value, Mapping):
                raise TypeError(f"estimate ledger line {number} is not an object")
            seq = self._integer(value.get("seq"), "seq")
            if seq != expected_seq:
                raise ValueError(
                    f"estimate ledger line {number} has seq {seq}, expected {expected_seq}"
                )
            previous = EstimateLedger._text(value.get("previous_digest"), "previous_digest")
            if previous != expected_previous:
                raise ValueError(f"estimate ledger line {number} breaks the digest chain")
            payload = value.get("payload")
            if not isinstance(payload, Mapping):
                raise TypeError(f"estimate ledger line {number} has no object payload")
            digest = EstimateLedger._text(value.get("digest"), "digest")
            if digest != EstimateLedger._digest(
                {key: item for key, item in value.items() if key != "digest"}
            ):
                raise ValueError(f"estimate ledger line {number} has an invalid digest")
            records.append(value)
            expected_previous, expected_seq = digest, seq + 1
        return tuple(records)

    @staticmethod
    def _integer(value: object, field: str) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f"estimate ledger {field} must be an integer")
        return value

    @staticmethod
    def _input_digest(record: Mapping[str, object]) -> str | None:
        stored = record.get("input_digest")
        if isinstance(stored, str):
            return stored
        payload = record.get("payload")
        if not isinstance(payload, Mapping):
            return None
        return EstimateLedger._digest(
            {key: value for key, value in payload.items() if key != "recorded_at"}
        )
