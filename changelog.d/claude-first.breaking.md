- **Claude is chosen first.** A local engine now takes work only when `--engines` or
  `[engines].enabled` names it, or a declared failover does; its feature switch alone no longer
  routes BUILD to it. To build on a local model, run `vibey worker --engines gptossloop`.
- When no engine can take a job and waiting cannot change that (not installed, not conformant,
  login failed), the job parks at a `no_usable_engine` gate with each reason, instead of being
  deferred forever.
