# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

"""The harness's one file store per machine (sub-doctrine 8.e, ADR-0045 sections 3 and 9,
issue #452)."""

import dataclasses
import json
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import structlog

from vibey.domain.engine.contracts.malformed_test_harness_message import MalformedTestHarnessMessage
from vibey.domain.engine.contracts.test_run_request import TestRunRequest
from vibey.domain.engine.models.dead_letter import DeadLetter
from vibey.domain.engine.models.dead_letter_answer import DeadLetterAnswer
from vibey.domain.engine.models.recorded_attempt import RecordedAttempt
from vibey.domain.engine.models.test_run_result import TestRunResult
from vibey.domain.engine.services.interfaces.test_harness_codec_interface import (
    TestHarnessCodecInterface,
)
from vibey.domain.engine.services.interfaces.test_run_record_codec_interface import (
    TestRunRecordCodecInterface,
)
from vibey.domain.engine.services.test_run_record import TestRunRecord
from vibey.infrastructure.engine.services.atomic_file import AtomicFile
from vibey.infrastructure.engine.services.interfaces.atomic_file_interface import (
    AtomicFileInterface,
)
from vibey.infrastructure.engine.services.interfaces.file_test_run_store_interface import (
    FileTestRunStoreInterface,
)


class FileTestRunStore(FileTestRunStoreInterface):
    """Every write is atomic, because readers run outside the machine lock. An attempt number
    and a dead letter are claimed with `os.link`, which fails if the name is taken. Files are
    0o600 and directories 0o700."""

    __test__ = False

    DIRECTORIES = (
        "requests",
        "answers",
        "runs",
        "running",
        "logs",
        "data",
        "dead",
        "malformed",
    )
    logger = structlog.get_logger(__name__)

    def __init__(
        self,
        root: Path,
        *,
        messages: TestHarnessCodecInterface,
        records: TestRunRecordCodecInterface,
        files: AtomicFileInterface | None = None,
    ) -> None:
        self._root = root
        self._messages = messages
        self._records = records
        self._files = files or AtomicFile()

    def ensure(self) -> None:
        for directory in (self._root, *(self._root / name for name in self.DIRECTORIES)):
            self._directory(directory)

    # -- requests and answers --------------------------------------------------------------

    def put_request(self, request: TestRunRequest) -> Path:
        path = self._root / "requests" / f"{request.request_id}.json"
        self._files.write(path, self._messages.to_bytes(request))
        return path

    def take_request(self, path: Path) -> TestRunRequest:
        message = self._messages.from_bytes(path.read_bytes())
        if not isinstance(message, TestRunRequest):
            raise MalformedTestHarnessMessage(f"{path.name} holds a result, not a request")
        return message

    def put_answer(self, result: TestRunResult) -> None:
        self._files.write(self._answer_path(result.request_id), self._messages.to_bytes(result))

    def answer(self, request_id: UUID) -> TestRunResult | None:
        path = self._answer_path(request_id)
        return self._result(path) if path.exists() else None

    def recent_answers(self, limit: int) -> tuple[TestRunResult, ...]:
        newest = sorted(
            (self._root / "answers").glob("*.json"),
            key=lambda path: (path.stat().st_mtime_ns, path.name),
            reverse=True,
        )
        found: list[TestRunResult] = []
        for path in newest:
            if len(found) >= limit:
                break
            try:
                found.append(self._result(path))
            except (OSError, MalformedTestHarnessMessage) as exc:
                self.logger.warning(
                    "test_harness_answer_unreadable", path=str(path), error=str(exc)
                )
        return tuple(found)

    # -- attempts ----------------------------------------------------------------------------

    def begin(self, record: TestRunRecord) -> TestRunRecord:
        directory = self._key_directory(record.key)
        self._directory(directory.parent)
        self._directory(directory)
        number = 1 + max((int(path.stem) for path in self._attempt_files(directory)), default=0)
        while True:
            numbered = dataclasses.replace(record, attempt=number)
            path = directory / f"{number:06d}.json"
            if self._claim(path, self._records.to_bytes(numbered)):
                break
            number += 1
        marker = json.dumps({"key": record.key, "attempt": number})
        self._files.write(self._marker(record.run_id), marker.encode("utf-8"))
        return numbered

    def finish(self, record: TestRunRecord) -> None:
        if record.outcome is None:
            raise ValueError("finish needs a terminal record: its outcome is None")
        path = self._key_directory(record.key) / f"{record.attempt:06d}.json"
        if path.exists() and self._record(path).outcome is not None:
            raise ValueError("a terminal test-run record is never rewritten")
        self._files.write(path, self._records.to_bytes(record))
        self._marker(record.run_id).unlink(missing_ok=True)

    def attempts(self, key: str) -> tuple[TestRunRecord, ...]:
        found = [self._record(path) for path in self._attempt_files(self._key_directory(key))]
        return tuple(sorted(found, key=lambda record: record.attempt))

    def attempts_as_recorded(self, key: str) -> tuple[RecordedAttempt, ...]:
        return tuple(
            record.as_attempt(answered=self.is_answered(record.run_id))
            for record in self.attempts(key)
        )

    def running(self) -> tuple[TestRunRecord, ...]:
        """The unfinished attempts that have a running marker.

        A marker left beside a terminal attempt (a death between the two writes of `finish`) is
        not running.
        """
        found: list[TestRunRecord] = []
        for marker in sorted((self._root / "running").glob("*.json")):
            try:
                named = json.loads(marker.read_bytes())
                path = self._key_directory(named["key"]) / f"{int(named['attempt']):06d}.json"
                record = self._record(path)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                self.logger.warning(
                    "test_harness_marker_unreadable", path=str(marker), error=str(exc)
                )
                continue
            if record.outcome is None:
                found.append(record)
        return tuple(found)

    # -- paths -------------------------------------------------------------------------------

    def log_path(self, run_id: UUID) -> Path:
        return self._root / "logs" / f"{run_id}.log"

    def supervisor_log_path(self, request_id: UUID) -> Path:
        return self._root / "logs" / f"supervisor-{request_id}.log"

    def data_dir(self, run_id: UUID) -> Path:
        path = self._root / "data" / str(run_id)
        self._directory(path)
        return path

    # -- dead letters ------------------------------------------------------------------------

    def dead_letter(self, letter: DeadLetter) -> None:
        self._claim(self._letter_path(letter.run_id), self._records.to_bytes(letter))

    def dead_letter_by_run(self, run_id: UUID) -> DeadLetter | None:
        path = self._letter_path(run_id)
        return self._letter(path) if path.exists() else None

    def dead_letter_for_request(self, request_id: UUID) -> DeadLetter | None:
        for letter in self.dead_letters(include_answered=True):
            if letter.request_id == request_id:
                return letter
        return None

    def dead_letters(self, *, include_answered: bool = False) -> tuple[DeadLetter, ...]:
        letters = [
            self._letter(path)
            for path in (self._root / "dead").glob("*.json")
            if not path.name.endswith(".answer.json")
        ]
        return tuple(
            sorted(
                (
                    letter
                    for letter in letters
                    if include_answered or not self.is_answered(letter.run_id)
                ),
                key=lambda letter: (letter.dead_lettered_at, str(letter.run_id)),
            )
        )

    def answer_dead_letter(self, answer: DeadLetterAnswer) -> None:
        path = self._root / "dead" / f"{answer.run_id}.answer.json"
        if not self._claim(path, self._records.to_bytes(answer)):
            raise ValueError(f"dead letter {answer.run_id} is already answered")

    def is_answered(self, run_id: UUID) -> bool:
        return (self._root / "dead" / f"{run_id}.answer.json").exists()

    # -- malformed messages --------------------------------------------------------------------

    def put_malformed(
        self, raw: bytes, *, message_id: str | None, reason: str, received_at: datetime
    ) -> Path:
        stem = self._root / "malformed" / str(uuid4())
        sidecar = {
            "message_id": message_id,
            "reason": reason,
            "received_at": received_at.isoformat(),
        }
        self._files.write(stem.with_suffix(".bin"), raw)
        self._files.write(stem.with_suffix(".json"), json.dumps(sidecar).encode("utf-8"))
        return stem.with_suffix(".bin")

    def malformed(self) -> tuple[Path, ...]:
        return tuple(sorted((self._root / "malformed").glob("*.bin")))

    # -- retention ---------------------------------------------------------------------------

    def prune(self, *, older_than: datetime) -> int:
        """Remove what is older than `older_than`, and say how many entries went.

        Never an unfinished or running attempt, its log or its data, an unanswered dead letter,
        or a malformed message.
        """
        cutoff = older_than.timestamp()
        running = {str(record.run_id) for record in self.running()}
        removed = 0
        for path in (self._root / "runs").glob("*/*/*.json"):
            if self._old(path, cutoff) and self._terminal(path):
                removed += self._remove(path)
        for path in (self._root / "logs").glob("*.log"):
            if path.stem not in running and self._old(path, cutoff):
                removed += self._remove(path)
        for path in (self._root / "data").glob("*"):
            if path.name not in running and self._old(path, cutoff):
                shutil.rmtree(path)
                removed += 1
        for directory in ("answers", "requests"):
            for path in (self._root / directory).glob("*.json"):
                if self._old(path, cutoff):
                    removed += self._remove(path)
        for answer in (self._root / "dead").glob("*.answer.json"):
            letter = answer.with_name(answer.name.removesuffix(".answer.json") + ".json")
            if self._old(answer, cutoff) and (not letter.exists() or self._old(letter, cutoff)):
                if letter.exists():
                    removed += self._remove(letter)
                removed += self._remove(answer)
        return removed

    # -- helpers -----------------------------------------------------------------------------

    def _terminal(self, path: Path) -> bool:
        """An attempt that cannot be read is kept: it is evidence."""
        try:
            return self._record(path).outcome is not None
        except (OSError, MalformedTestHarnessMessage) as exc:
            self.logger.warning("test_harness_attempt_unreadable", path=str(path), error=str(exc))
            return False

    @staticmethod
    def _old(path: Path, cutoff: float) -> bool:
        return path.lstat().st_mtime < cutoff

    @staticmethod
    def _remove(path: Path) -> int:
        path.unlink(missing_ok=True)
        return 1

    @staticmethod
    def _directory(path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.chmod(0o700)

    @staticmethod
    def _claim(path: Path, data: bytes) -> bool:
        """Create `path` holding `data`, or return False when the name is taken."""
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            os.link(temporary, path)
        except FileExistsError:
            return False
        finally:
            Path(temporary).unlink(missing_ok=True)
        return True

    def _answer_path(self, request_id: UUID) -> Path:
        return self._root / "answers" / f"{request_id}.json"

    def _letter_path(self, run_id: UUID) -> Path:
        return self._root / "dead" / f"{run_id}.json"

    def _marker(self, run_id: UUID) -> Path:
        return self._root / "running" / f"{run_id}.json"

    def _key_directory(self, key: str) -> Path:
        if not key.isalnum():
            raise ValueError(f"a key is letters and digits, got {key!r}")
        return self._root / "runs" / key[:2] / key

    @staticmethod
    def _attempt_files(directory: Path) -> list[Path]:
        return [path for path in directory.glob("*.json") if path.stem.isdigit() and path.is_file()]

    def _result(self, path: Path) -> TestRunResult:
        message = self._messages.from_bytes(path.read_bytes())
        if not isinstance(message, TestRunResult):
            raise MalformedTestHarnessMessage(f"{path.name} holds a request, not a result")
        return message

    def _record(self, path: Path) -> TestRunRecord:
        value = self._records.from_bytes(path.read_bytes())
        if not isinstance(value, TestRunRecord):
            raise MalformedTestHarnessMessage(f"{path.name} does not hold an attempt")
        return value

    def _letter(self, path: Path) -> DeadLetter:
        value = self._records.from_bytes(path.read_bytes())
        if not isinstance(value, DeadLetter):
            raise MalformedTestHarnessMessage(f"{path.name} does not hold a dead letter")
        return value
