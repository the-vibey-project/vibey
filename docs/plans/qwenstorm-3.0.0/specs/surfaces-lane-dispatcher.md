
## Where it landed

Issue #970. The requirements above are kept as written; the paths they name predate the
current layout. The dispatcher is `SurfaceRequestDispatcher` in
`src/vibey/infrastructure/engine/services/surface_request_dispatcher.py`; tests are
`tests/infrastructure/surface_lanes/test_dispatcher.py`. Differences:

- `codec`, `redactor` and `catalogue` default to `None` and are built in place; there are no
  `SURFACE_PROTOCOL`, `SURFACE_REDACTOR` or `CATALOGUE` module constants.
- Arguments that cannot be redacted one by one (the handler rejects a request with a missing
  argument, and it still owes a dead letter) are replaced by one digest, `retained` false.
  Without this the redactor raised and the delivery was never settled.
- An unexpected executor error, a failed reply and a refused dead letter log the error's type
  only, and the `ERROR` reply's detail is that type.
