- **A successful `claudeloop` BUILD run is recorded as successful.** claudeloop wrote its
  terminal status before its verdict, and vibey stopped reading at the status, so finished
  work was failed as "engine run did not report completion" and run again. claudeloop now
  writes the verdict first, and vibey keeps reading after a terminal status until the verdict
  arrives, the process exits or 5 seconds pass.
- `vibey doctor --conformance` reads a run as BUILD does: once, and only a verdict event
  counts. It no longer accepts `meta.json` status `finished` in its place.
- "engine run did not report completion" now names the run, its status and whether a verdict
  arrived.
