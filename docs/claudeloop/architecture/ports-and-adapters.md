# Ports and adapters

The application and infrastructure layers are fully implemented (milestone M2).
This page documents the actual port shapes and their concrete adapters —
for the design rationale behind choosing this pattern, see
[`../plans/architecture-and-roadmap.md`](../plans/architecture-and-roadmap.md)
and [ADR 0001](../../architecture/decisions/claudeloop/0001-onion-architecture-with-import-linter.md).

## Why ports are `Protocol`, not `ABC`

Every port is a `typing.Protocol`, not an
abstract base class. Two reasons:

1. **Structural typing keeps `application/` free of any import from
   `infrastructure/`.** A `Protocol` describes a shape; nothing has to
   inherit from it. `import-linter`'s "infrastructure only reachable from
   bootstrap" contract is easy to keep because no adapter has to
   inherit from anything: with `Protocol`, the adapter simply implements the
   right methods and duck-types into place.
2. **Fakes for tests are trivial.** `FakeAgentGateway` and friends in
   `tests/application/claudeloop/fakes.py` don't inherit from anything either; they
   just need the right method signatures, which `mypy --strict` verifies
   against the `Protocol` at type-check time — see `test_runner.py` for the
   fakes exercising the real `AutonomousRunner`, including the
   credit-top-up scenario end to end.

## Ports and their adapters

Each port is a `Protocol` in `src/vibey/application/claudeloop/services/interfaces/`. Adapter paths
below are under `src/vibey/infrastructure/claudeloop/`.

| Port | Responsibility | Real adapter | Fake (`tests/application/claudeloop/fakes.py`) |
|---|---|---|---|
| `AgentGateway` | Drive a live `ClaudeSDKClient` session — never `query()`, which raises after an error result and exits the process (see [ADR 0002](../../architecture/decisions/claudeloop/0002-agent-sdk-over-subprocess.md)) | `services/claude_agent_gateway.py::ClaudeAgentGateway` (production); `services/scripted_agent_gateway.py::ScriptedAgentGateway` (test-only, via bootstrap env gate) | `FakeAgentGateway` — replays a scripted list of `TurnOutcome`s |
| `CapacityProbe` | Run the cheap, throwaway turn used while waiting | `services/claude_capacity_probe.py::ClaudeCapacityProbe` | `FakeCapacityProbe` — replays scripted `TurnSignals` |
| `SessionCatalog` | List/resolve sessions via the SDK's `list_sessions()` | `services/sdk_session_catalog.py::SdkSessionCatalog` | a plain stub class in `tests/application/test_usecases.py` |
| `ApiGateway` | Invoke a generated REST command against `anthropic.Anthropic()` | `controllers/anthropic_api_gateway.py::AnthropicApiGateway` | — |
| `Clock` | `now()` | `services/system_clock.py::SystemClock` | `FakeClock` — settable, doesn't advance on its own |
| `Sleeper` | `await sleep_until(instant)` | `services/anyio_sleeper.py::AnyioSleeper` | `FakeSleeper` — advances the paired `FakeClock` instantly, records what it was asked to wait for |
| `ProgressReporter` | Human-readable progress to the console | `services/console_progress_reporter.py::ConsoleProgressReporter` | `FakeProgressReporter` — records calls |
| `AuditLog` | Append-only JSONL of every recorded event | `services/jsonl_audit_log.py::JsonlAuditLog` | `FakeAuditLog` — in-memory list |
| `Notifier` | Tell a human something needs attention | `services/stderr_notifier.py::StderrNotifier` | `FakeNotifier` in `tests/application/claudeloop/fakes.py` |
| `RunStateStore` | Persist run state so a killed run is resumable | `repositories/file_run_state_store.py::FileRunStateStore` | `FakeStateStore` |
| `SessionLock` | Advisory file lock preventing two runners driving one session | `services/file_session_lock.py::FileSessionLock` | `FakeSessionLock` |
| `RunControl` | Poll mid-run operator commands (stop / prompt / permission / resources / …) | `services/file_run_control.py::FileRunControl` | `FakeRunControl` |
| `RunEventSink` | Realtime redacted event stream | `services/jsonl_run_event_sink.py::JsonlRunEventSink` | `FakeEventSink` |
| `SavePointStore` | Git save points + unwind | `repositories/git_save_point_store.py::GitSavePointStore` | `FakeSavePointStore` |
| `RunResources` | Run-scoped attachments / skills / folders / memories applied mid-run | `services/resource_port_adapter.py::ResourcePortAdapter` over `RunResourceStore` | `_NullRunResources` / test fakes |
| `StateBus` | Publish phase/status for external pollers | `services/file_state_bus.py::FileStateBus` | `_NullStateBus` |
| `StreamUi` | Optional Textual token stream | `services/stream_app.py` | `_NullStreamUi` / `BufferingStreamUi` |
| `Logger` | Structured application logging | `services/structlog_app_logger.py::StructlogAppLogger` | `FakeLogger` |

`RunStateStore`, `SessionLock`, and `Notifier` are wired into
`AutonomousRunner` via `RunnerContext.build_runner`. Mid-run operator commands
resolve the active run under `.claudeloop/runs/<run_id>/` (see also
`bootstrap/claudeloop/services/bootstrap_ops.py` for CLI-side enqueue helpers).

There's also a narrower `DoctorEnvironmentInterface` protocol, since `doctor` is
deliberately cheap to run and shouldn't need a full `AgentGateway`. Its real
adapter is `services/real_doctor_environment.py::RealDoctorEnvironment`, which
shells out to `claude auth status` and `claude mcp list` — the authoritative
sources, rather than re-parsing config files whose format the docs warn
changes between releases.

## Why `FakeClock`/`FakeSleeper`, not `unittest.mock` or real sleeping

The waiting policy in `domain/claudeloop/services/waiting.py` is designed around instants, not
durations, precisely so the application-layer tests never need to sleep for
real. `FakeClock` holds a settable "now"; `FakeSleeper.sleep_until(instant)`
jumps the paired clock straight to `instant` instead of blocking. This is
what lets `tests/application/claudeloop/test_runner.py` exercise a full credit-top-up
sequence — several failed probes, then a resumed run — in milliseconds of
real wall-clock test time. See
[`../contributing/testing.md`](../contributing/testing.md) for why
`unittest.mock.patch("time.sleep")` was rejected in favor of this (a real
port + fake beats patching a stdlib call every test file has to remember to
do consistently).

## The composition root

`src/vibey/bootstrap/claudeloop/services/runner_context.py` is where adapters are wired to
ports. `build_runner` assembles the gateway, capacity probe, clock, sleeper, audit log and
progress reporter into an `AutonomousRunner`; `build_session_catalog` and
`build_doctor_environment` build the two narrower adapters.

The CLI commands call into these and then drive the returned objects — they never construct a
`ClaudeAgentGateway` directly. This is the seam that makes it possible to swap an adapter (say, a
different `Notifier` backend) without touching the application or CLI layers.
