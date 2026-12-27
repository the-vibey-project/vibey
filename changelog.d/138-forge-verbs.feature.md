- The review chain, the branch sync, the commit-subject check and the release-surfaces
  channel restore ask the forge through `vibey-gh forge`, falling back to `gh` only when the
  installed release has no such verb (#138). `vibey-gh forge change-request view --field`
  now asks GitHub for that one field rather than every fact, so a narrow lookup needs no
  more permission than it did. No workflow permission changed. The commit-subject check's
  stale-head test is its own step, after the tooling install.
