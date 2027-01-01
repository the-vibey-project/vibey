# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""Every repository port with a PostgreSQL adapter is held to a contract (#439).

The lists are written out. A new repository or store port fails here until someone
says which contract binds it, or that it has no PostgreSQL adapter.
"""

from pathlib import Path

from tests.fakes.registry import REGISTRY

_HERE = Path(__file__).resolve().parent

CONTRACTS: dict[str, str] = {
    "EngineHealthRepositoryInterface": "test_engine_health_contract.py",
    "AcpSessionRepositoryInterface": "test_operator_stores_contract.py",
    "GateNoticeStoreInterface": "test_operator_stores_contract.py",
    "JobPriorityStoreInterface": "test_operator_stores_contract.py",
    "ProjectAbandonmentStoreInterface": "test_operator_stores_contract.py",
    "ProjectBudgetStoreInterface": "test_operator_stores_contract.py",
    "ProjectConfigStoreInterface": "test_operator_stores_contract.py",
    "DeploymentStartStoreInterface": "test_operator_stores_contract.py",
    "DesignSkipStoreInterface": "test_operator_stores_contract.py",
    "QueueReapStoreInterface": "test_operator_stores_contract.py",
    "UltraControlStoreInterface": "test_operator_stores_contract.py",
    "EngineDispatchStorePortInterface": "test_operator_stores_contract.py",
    "FailoverEventStoreInterface": "test_operator_stores_contract.py",
    "HandoffStoreInterface": "test_handoff_store_contract.py",
    "HumanGateRepositoryInterface": "test_human_gate_contract.py",
    "JobRepositoryInterface": "test_job_repository_contract.py",
    "LedgerSearchInterface": "test_ledger_search_contract.py",
    "LedgerSegmentStoreInterface": "test_ledger_segment_store_contract.py",
    "PostgresLedgerRepositoryInterface": "test_ledger_repository_contract.py",
    "PostgresSurfaceDeadLetterRepositoryInterface": "test_surface_records_contract.py",
    "PostgresSurfaceOperationRepositoryInterface": "test_surface_records_contract.py",
    "ProjectRepositoryInterface": "test_project_repository_contract.py",
    "ProjectStoreInterface": "test_project_repository_contract.py",
    "RotationCursorRepositoryInterface": "test_rotation_cursor_contract.py",
}
WITHOUT_POSTGRESQL = frozenset(
    {
        "ConfigStorePortInterface",
        "DeploymentConsentStoreInterface",
        "DeploymentSpecStoreInterface",
        "DesignSpecRepositoryInterface",  # spec files in the project's checkout
        "LedgerArchiveStoreInterface",  # archived segments are objects in the blob store
        "LedgerShardStoreInterface",
        "LoopCursorStoreInterface",  # cursor files in the loop's state directory
        "QueuedConfigStoreInterface",  # carried by the configuration lane
        "RouteStoreInterface",  # route files in the loop's state directory
        "RunResultStoreInterface",  # result files beside the run's diagnostics
        "RunStateStoreInterface",  # run-state files in the runner's directory
        "SkipStoreInterface",  # skips are lines in an append-only JSONL file
        "TestHarnessRunStoreInterface",  # run records are files in the harness directory
        "VisualInventoryRepositoryInterface",  # inventory files in the project's checkout
    }
)


def _registered() -> set[str]:
    return {registration.port.__name__ for registration in REGISTRY}


def test_every_repository_or_store_port_is_accounted_for() -> None:
    stores = {name for name in _registered() if "Repository" in name or "Store" in name}

    assert stores - set(CONTRACTS) - WITHOUT_POSTGRESQL == set()
    assert set(CONTRACTS) & WITHOUT_POSTGRESQL == set()
    assert (set(CONTRACTS) | WITHOUT_POSTGRESQL) - _registered() == set()


def test_each_listed_contract_runs_the_fake_and_postgresql() -> None:
    for name in set(CONTRACTS.values()):
        source = (_HERE / name).read_text(encoding="utf-8")
        assert "params=backends()" in source or "database: MigratedDatabase | None" in source, name
