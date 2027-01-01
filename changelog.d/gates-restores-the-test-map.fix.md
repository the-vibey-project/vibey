* **ci:** a narrowed pull request's `gates` job now restores the affected-tests map `plan`
  selected with. Without it the job ran the whole suite on one runner and was cancelled at its
  45-minute limit. `vibey-gh cover-changed` now says why it runs the full suite before the tests
  start.
