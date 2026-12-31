* **engine:** the planner is shown the repository's tracked files, so planned paths are no
  longer guesses, and the builder is told the list is a hint. Every item now builds on the walking
  skeleton, items planning the same file are chained, and a `--cov-fail-under` with no `--cov` is
  refused.
