* **engine:** on the PostgreSQL queue, `build.verify` and `build.integrate` jobs are now claimed
  before older `build.implement` jobs, so a built item is checked and merged before another is
  started.
