# The delivery forecast is published from the operator's machine

**Status:** accepted: the operator ruled "run forecast locally" (#1560) and ratifies by merging ·
**Date:** 2026-12-27 · **Issue:** [#1560](https://github.com/the-vibey-project/vibey/issues/1560), from #134

## Context

`vibey-gh forecast` reads billing from a JSON Lines export that exists only where the project
database is. The hosted hourly job had none, so every page it published read "billing ledger
unavailable". The totals are private.

## Options

- Commit the export: publishes dollar and turn totals, and history cannot unpublish them.
- Send it to the workflow: needs a credential, and the totals leave the machine.
- Run the forecast where the export is, and publish no totals. Chosen.

## Decision

- The hosted job forecasts with `--no-record --no-report` and publishes nothing.
- The published ledger and page are made by running `vibey-gh forecast` on the operator's
  machine and merging the result.
- `[estimate.forecast] publish_billing` is `false`: the ledger, the page and the summary say
  whether billing was measured, and carry nothing derived from it.
- The billing export is in `.gitignore`.

## Consequences

The page is only as fresh as the operator's last run. Billing predictions cannot be graded
from the published ledger, because it no longer holds them.
