* **engine:** a mixed repository can declare several test runners (`[[gates.runners]]`), how each
  is used (`usage`, `accepts`), and a `setup` step run in each clean checkout before its gates.
  `[build] review_plan = true` holds BUILD until you have read the plan; `vibey plan show` and
  `vibey plan set-command` read and correct its commands. The `vibey.toml` warning now says what
  is and is not ignored.
