# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The append-only, digest-chained measurement log (#644, sub-doctrine 8.g)."""

import json
import threading
from pathlib import Path

import pytest

from vibey.infrastructure.gh.repositories.interfaces.measurement_log_interface import (
    MeasurementLogInterface,
)
from vibey.infrastructure.gh.repositories.measurement_log import MeasurementLog


def _payload(identity: str = "m1") -> dict[str, object]:
    return {
        "schema": "vibey.measurement/1",
        "measurement_id": identity,
        "ended_at": "2026-09-18T12:00:00+00:00",
    }


def _log(path: Path, count: int = 3) -> Path:
    log = MeasurementLog()
    for i in range(1, count + 1):
        log.append(_payload(f"m{i}"), path)
    return path


def test_appends_number_and_chain(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "measurements.jsonl"
    log = MeasurementLog()
    assert [log.append(_payload(f"m{i}"), path) for i in (1, 2, 3)] == [1, 2, 3]
    first, second, third = log.read(path)
    assert [r["measurement_id"] for r in (first, second, third)] == ["m1", "m2", "m3"]
    assert first["previous_digest"] == "0" * 64
    assert second["previous_digest"] == first["digest"]
    assert first["produced_at"] == "2026-09-18T12:00:00+00:00"


def test_append_is_idempotent_by_measurement_id(tmp_path: Path) -> None:
    path = _log(tmp_path / "m.jsonl")
    size = path.stat().st_size
    assert MeasurementLog().append(_payload("m1"), path) == 1
    assert path.stat().st_size == size


@pytest.mark.parametrize(
    "payload",
    [
        {"schema": "other/1", "measurement_id": "m"},
        {"schema": "vibey.measurement/1"},
        {"schema": "vibey.measurement/1", "measurement_id": ""},
        {"schema": "vibey.measurement/1", "measurement_id": 3},
    ],
)
def test_a_payload_that_is_not_a_measurement_is_refused(
    tmp_path: Path, payload: dict[str, object]
) -> None:
    with pytest.raises(ValueError, match="vibey.measurement/1 payloads"):
        MeasurementLog().append(payload, tmp_path / "m.jsonl")
    assert not (tmp_path / "m.jsonl").exists()


def test_a_missing_log_reads_empty(tmp_path: Path) -> None:
    assert MeasurementLog().read(tmp_path / "none.jsonl") == ()


def test_blank_lines_are_skipped(tmp_path: Path) -> None:
    path = _log(tmp_path / "m.jsonl", 1)
    path.write_text(path.read_text() + "\n\n")
    assert len(MeasurementLog().read(path)) == 1


def _rewrite(line: str, **changes: object) -> str:
    """The line with `changes`, re-digested so only the changed check can fail."""
    record = json.loads(line)
    record.update(changes)
    record.pop("digest")
    record["digest"] = MeasurementLog._digest(record)
    return json.dumps(record)


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (lambda a, b: [a, b.replace('"m2"', '"mX"')], "line 2: has an invalid digest"),
        (lambda a, b: [b], "line 1: has seq 2, expected 1"),
        (lambda a, b: [a, _rewrite(b, seq=True)], "line 2: has seq True, expected 2"),
        (lambda a, b: [a, _rewrite(b, format="x")], "line 2: has format 'x'"),
        (
            lambda a, b: [a, _rewrite(b, previous_digest="1" * 64)],
            "line 2: breaks the digest chain",
        ),
        (lambda a, b: [a, _rewrite(b, payload=[1])], "line 2: has no object payload"),
        (lambda a, b: [a, _rewrite(b, measurement_id=2)], "line 2: has no measurement_id"),
        (lambda a, b: [a, "{nope"], "line 2: is not JSON"),
        (lambda a, b: [a, "[1]"], "line 2: is not an object"),
    ],
)
def test_tampering_is_detected(tmp_path: Path, damage: object, message: str) -> None:
    path = _log(tmp_path / "m.jsonl", 2)
    lines = path.read_text().splitlines()
    path.write_text("\n".join(damage(*lines)) + "\n")  # type: ignore[operator]
    with pytest.raises(ValueError, match=message):
        MeasurementLog().read(path)
    with pytest.raises(ValueError, match=message):
        MeasurementLog().append(_payload("m9"), path)


def test_concurrent_appenders_never_share_a_seq(tmp_path: Path) -> None:
    path = tmp_path / "m.jsonl"

    def worker(n: int) -> None:
        log = MeasurementLog()
        for i in range(25):
            log.append(_payload(f"{n}-{i}"), path)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    records = MeasurementLog().read(path)
    assert [r["seq"] for r in records] == list(range(1, 101))


def test_the_log_satisfies_its_interface() -> None:
    assert isinstance(MeasurementLog(), MeasurementLogInterface)
