# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Example 06 — Best-effort counters.

``bump_counter`` is the canonical observability primitive: thread-safe,
never raises, no external dependencies. The library uses it internally to
track alerts, retries, ingress rejections, etc. Apps use the same API for
their own metrics.

Naming convention: ``{namespace}.{event}.{outcome}`` — dotted, lowercase.
Examples:
- ``alerts.{warn,error,critical}``
- ``attachment.rejected.{unsupported_type,mime,size_cap,magic_byte}``
- ``ai.tokens.total``, ``ai.cost_usd_micros``, ``ai.calls``
"""

from __future__ import annotations

import os
import threading

os.environ.setdefault("USE_MOCK_BOOTSTRAP", "true")
os.environ.setdefault("AZURE_BOOTSTRAP_ALLOW_RESET", "1")

from vibey.infrastructure.bootstrap.services.counters import Counters


def main() -> None:
    Counters._reset_counters()

    # ── 1. Simple sequential counts ────────────────────────────────────
    for _ in range(5):
        Counters.bump_counter("example.requests.received")
    Counters.bump_counter("example.requests.completed", n=3)
    Counters.bump_counter("example.requests.failed", n=2)

    # ── 2. Thread-safe under contention ────────────────────────────────
    def worker() -> None:
        for _ in range(100):
            Counters.bump_counter("example.concurrent.shared")

    threads = [threading.Thread(target=worker) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # ── 3. Never raises on bad input ───────────────────────────────────
    Counters.bump_counter("")  # type: ignore[arg-type]   silently no-op
    Counters.bump_counter(None)  # type: ignore[arg-type] silently no-op

    snap = Counters.counter_snapshot()

    # ── Verified summary ───────────────────────────────────────────────
    print()
    print("verified:")
    print(f"  sequential received           : {snap['example.requests.received']}")
    print(f"  sequential completed (n=3)    : {snap['example.requests.completed']}")
    print(f"  10 threads × 100 increments   : {snap['example.concurrent.shared']} (expect 1000)")
    print(f"  empty / None key ignored      : {'(none)' not in snap}")
    print(f"  total counter names tracked   : {len(snap)}")


if __name__ == "__main__":
    main()


# ── Expected output ──
# verified:
#   sequential received           : 5
#   sequential completed (n=3)    : 3
#   10 threads × 100 increments   : 1000 (expect 1000)
#   empty / None key ignored      : True
#   total counter names tracked   : 4
