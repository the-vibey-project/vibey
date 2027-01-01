* **engine:** `[gates] exclusive` names gate commands that must not run at the same time, such
  as suites sharing one emulator. A worker with `--parallelism` above 1, or a second worker on
  the machine, runs them one at a time.
