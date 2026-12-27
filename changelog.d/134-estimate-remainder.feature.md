`vibey-gh estimate` can take a pin from the lockfile (`[estimate] locked_pins`, `pin_lock`), and
this repository now declares its pins and per-stage network endpoints, so software stability and
the three network coordinates are measured (#134). Endpoints are contacted only with `--online`.
