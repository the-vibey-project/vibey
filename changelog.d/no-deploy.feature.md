* **engine:** `vibey new --no-deploy`, or `[deploy] skip = true`, finishes a project locally
  after REVIEW without asking about deployment. Existing projects pick it up with
  `vibey config refresh --table deploy`, and editors and AI tools set it with `no_deploy` or
  `/build <name> --no-deploy`.
