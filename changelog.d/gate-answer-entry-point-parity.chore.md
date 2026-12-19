A meta-test now fails when a new code path answers a gate for a scoped principal without consulting `HubScopePolicy.action_for_gate`, so the spend-gate rule cannot be bypassed by a new entry point.
