# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import os
import re
import subprocess
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from vibey.infrastructure.gh.controllers.interfaces.spawned_ollama_server_interface import (
    SpawnedOllamaServerInterface,
)
from vibey.infrastructure.gh.services.interfaces.ollama_client_interface import (
    OllamaClientInterface,
)
from vibey.infrastructure.gh.services.interfaces.slot_server_interface import SlotServerInterface
from vibey.infrastructure.gh.services.interfaces.text_file_reader_interface import (
    TextFileReaderInterface,
)
from vibey.infrastructure.gh.services.ollama_client import OllamaClient
from vibey.infrastructure.gh.services.slots import Slots
from vibey.infrastructure.gh.services.text_file_reader import TextFileReader


class SpawnedOllamaServer(SpawnedOllamaServerInterface, SlotServerInterface):
    """An `ollama serve` of its own, on its own port, restarted at each concurrency.

    Calibrating beside the production runner rather than restarting it keeps the production
    runner's process, settings and version exactly as they were: restoring is stopping this
    one. It is refused while the production runner has a model resident (`SlotSweep`
    checks), because two resident models bidding for one accelerator is the contention 8.c
    forbids and a measurement of it would be a measurement of the wrong thing. It starts
    with `OLLAMA_NOPRUNE` set, so it never prunes the shared model store, and with only the
    `OLLAMA_*` settings it is given plus the handful of variables a process needs to run --
    never the caller's whole environment.
    """

    _KEPT_ENV = ("HOME", "PATH", "TMPDIR", "USER", "LANG", "LC_ALL", "OLLAMA_MODELS")

    def __init__(
        self,
        binary: str,
        log_dir: Path,
        *,
        host: str = "127.0.0.1",
        port: int = Slots.DEFAULT_CALIBRATION_PORT,
        settings: Mapping[str, str] | None = None,
        environ: Mapping[str, str] | None = None,
        ready_timeout_s: float = 120.0,
        popen: Callable[..., Any] = subprocess.Popen,
        client_factory: Callable[[str], OllamaClientInterface] = OllamaClient,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        reader: TextFileReaderInterface | None = None,
    ) -> None:
        self._binary = binary
        self._log_dir = log_dir
        self.base_url = f"http://{host}:{port}"
        self._host_port = f"{host}:{port}"
        self._settings = dict(settings or {})
        self._environ = os.environ if environ is None else environ
        self._ready_timeout_s = ready_timeout_s
        self._popen = popen
        self._client_factory = client_factory
        self._sleep = sleep
        self._clock = clock
        self._reader: TextFileReaderInterface = reader or TextFileReader()
        self._process: Any = None
        self._log_path: Path | None = None

    def settings(self, parallel: int) -> dict[str, str]:
        """The `OLLAMA_*` settings a start at `parallel` slots uses -- recorded as evidence."""
        return {
            "OLLAMA_MAX_LOADED_MODELS": "1",
            "OLLAMA_KEEP_ALIVE": "30m",
            **self._settings,
            "OLLAMA_HOST": self._host_port,
            "OLLAMA_NUM_PARALLEL": str(parallel),
            "OLLAMA_NOPRUNE": "true",
        }

    def start(self, parallel: int) -> OllamaClientInterface:
        self.stop()
        client = self._client_factory(self.base_url)
        if client.version():
            raise RuntimeError(
                f"something already answers at {self.base_url}; a calibration will not share a"
                " port with another runner"
            )
        env = {key: self._environ[key] for key in self._KEPT_ENV if key in self._environ}
        env.update(self.settings(parallel))
        self._log_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
        self._log_path = self._log_dir / f"serve-{stamp}-p{parallel}.log"
        with self._log_path.open("ab") as log:
            self._process = self._popen(
                [self._binary, "serve"],
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )
        deadline = self._clock() + self._ready_timeout_s
        while self._clock() < deadline:
            if client.version():
                return client
            if self._process.poll() is not None:
                break
            self._sleep(0.5)
        tail = (self._reader.read(str(self._log_path)) or "")[-2000:]
        self.stop()
        raise RuntimeError(f"the calibration runner did not answer at {self.base_url}:\n{tail}")

    def stop(self) -> None:
        process, self._process = self._process, None
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=30)

    #: What the runner's own log says. llama-server names its slots and each slot's context;
    #: the rest are counted so a step can subtract what was true before it began.
    _SLOTS = re.compile(r"n_slots = (\d+), n_ctx_slot = (\d+)")
    _KV = re.compile(r"creating\s+(non-SWA|SWA) KV cache, size = (\d+) cells")
    _MIB = re.compile(r"^.*\b(?:KV|kv|compute buffer|model buffer)\b.*\bMiB\b.*$", re.MULTILINE)
    _LOAD = re.compile(r"loading model via|msg=\"starting runner\"")
    #: llama-server prints `truncated = 0` on every release; only a non-zero count, or a
    #: message saying the input was cut, is a truncation.
    _TRUNCATE = re.compile(
        r"truncated = [1-9]|truncating input|input (?:was )?truncated", re.IGNORECASE
    )
    _SHIFT = re.compile(r"context shift|n_discard|shifting context", re.IGNORECASE)
    _OVERFLOW = re.compile(r"exceeds the available context size")
    _DEVICE_FAILURE = re.compile(r"command buffer \d+ failed|failed to decode|decode\(\) failed")

    def log_facts(self) -> dict[str, Any]:
        text = self._reader.read(str(self._log_path)) if self._log_path else None
        if text is None:
            return {"readable": False}
        slots = self._SLOTS.findall(text)
        return {
            "readable": True,
            "log": str(self._log_path),
            "n_slots": int(slots[-1][0]) if slots else None,
            "n_ctx_slot": int(slots[-1][1]) if slots else None,
            "kv_cells": {kind: int(cells) for kind, cells in self._KV.findall(text)},
            "buffers": [line.strip()[-160:] for line in self._MIB.findall(text)][-8:],
            "loads": len(self._LOAD.findall(text)),
            "truncations": len(self._TRUNCATE.findall(text)),
            "shifts": len(self._SHIFT.findall(text)),
            "overflows": len(self._OVERFLOW.findall(text)),
            "device_failures": len(self._DEVICE_FAILURE.findall(text)),
        }
