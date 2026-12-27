# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).

from enum import StrEnum


class DeploymentFailureClass(StrEnum):
    TRANSIENT_CAPACITY = "transient_capacity"
    IDEMPOTENT_CONFLICT = "idempotent_conflict"
    CAP_EXHAUSTED = "cap_exhausted"
    MISSING_AUTHORITY = "missing_authority"
    POLICY_DENIAL = "policy_denial"
    AMBIGUOUS_CONFIGURATION = "ambiguous_configuration"
    DESTRUCTIVE_DATA_MIGRATION = "destructive_data_migration"
    RECOVERY_OUTSIDE_RUNBOOK = "recovery_outside_runbook"
    APPLICATION_DEFECT = "application_defect"
