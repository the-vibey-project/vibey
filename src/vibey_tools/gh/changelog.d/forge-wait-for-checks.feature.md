The forge adapters wait for a change request's checks to settle: Forgejo and GitLab poll with an injected sleep, and GitHub runs gh pr checks --watch.
