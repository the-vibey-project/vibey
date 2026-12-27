# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
from __future__ import annotations

import functools
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from vibey.infrastructure.engine.models.event_seq_orm import EventSeqOrm
from vibey.infrastructure.engine.models.job_dependency_orm import JobDependencyOrm
from vibey.infrastructure.engine.models.rotation_cursor_orm import RotationCursorOrm
from vibey.infrastructure.engine.repositories.interfaces.orm_models_interface import (
    OrmModelsInterface,
)
from vibey.infrastructure.engine.repositories.stored_enum import StoredEnum

if TYPE_CHECKING:
    pass


class OrmModels(OrmModelsInterface):
    """Pydantic-backed SQLAlchemy ORM projections for vibey's PostgreSQL schema.

    Migrations remain the authority for creating and evolving the schema. These
    SQLModel classes are the typed Python representation of every relation that a
    current migration leaves behind, including the provisioned projection tables
    and the migration catalog. They intentionally do not call ``create_all``:
    schema changes must stay forward-only, checksummed migrations.

    The live repositories still use asyncpg where PostgreSQL semantics are part of
    the contract (``FOR UPDATE SKIP LOCKED``, append-only rules, and transactional
    ``NOTIFY``). The ORM projection gives other adapters and tools a validated,
    Pydantic-native object model without weakening those paths.
    """

    PHASE_ENUM = StoredEnum(
        "intake",
        "design",
        "visual_design",
        "build",
        "review",
        "deploy_design",
        "deploy_execute",
        "deploy_review",
        "deploy",
        "done",
        "abandoned",
        name="phase",
        create_type=False,
        validate_strings=False,
    )

    PROVENANCE_ENUM = StoredEnum(
        "trusted",
        "agent",
        "untrusted",
        name="provenance",
        create_type=False,
        validate_strings=False,
    )

    JOB_STATE_ENUM = StoredEnum(
        "ready",
        "leased",
        "succeeded",
        "failed",
        "awaiting_human",
        "awaiting_capacity",
        "cancelled",
        name="job_state",
        create_type=False,
        validate_strings=False,
    )

    WORK_ITEM_STATE_ENUM = StoredEnum(
        "pending",
        "implementing",
        "verifying",
        "ready",
        "integrated",
        "blocked",
        "waived",
        name="work_item_state",
        create_type=False,
        validate_strings=False,
    )

    OPEN_KIND_ENUM = StoredEnum(
        "question",
        "decision",
        "assumption",
        "finding",
        name="open_kind",
        create_type=False,
        validate_strings=False,
    )

    CIRCUIT_STATE_ENUM = StoredEnum(
        "closed",
        "half_open",
        "open",
        name="circuit_state",
        create_type=False,
        validate_strings=False,
    )

    @staticmethod
    def _utc_now() -> datetime:
        """Provide a local value for timestamp fields before a row is flushed."""
        return datetime.now(UTC)

    @classmethod
    @functools.cache
    def orm_table_models(cls) -> tuple[type[Any], ...]:
        from vibey.infrastructure.engine.models.acp_session_event_orm import AcpSessionEventOrm
        from vibey.infrastructure.engine.models.acp_session_orm import AcpSessionOrm
        from vibey.infrastructure.engine.models.artifact_orm import ArtifactOrm
        from vibey.infrastructure.engine.models.budget_ledger_orm import BudgetLedgerOrm
        from vibey.infrastructure.engine.models.engine_health_orm import EngineHealthOrm
        from vibey.infrastructure.engine.models.event_orm import EventOrm
        from vibey.infrastructure.engine.models.forge_capture_orm import ForgeCaptureOrm
        from vibey.infrastructure.engine.models.forge_record_orm import ForgeRecordOrm
        from vibey.infrastructure.engine.models.handoff_orm import HandoffOrm
        from vibey.infrastructure.engine.models.human_gate_orm import HumanGateOrm
        from vibey.infrastructure.engine.models.job_orm import JobOrm
        from vibey.infrastructure.engine.models.job_outbox_orm import JobOutboxOrm
        from vibey.infrastructure.engine.models.ledger_segment_orm import LedgerSegmentOrm
        from vibey.infrastructure.engine.models.open_item_orm import OpenItemOrm
        from vibey.infrastructure.engine.models.project_orm import ProjectOrm
        from vibey.infrastructure.engine.models.schema_migration_orm import SchemaMigrationOrm
        from vibey.infrastructure.engine.models.surface_dead_letter_orm import (
            SurfaceDeadLetterOrm,
        )
        from vibey.infrastructure.engine.models.surface_operation_orm import SurfaceOperationOrm
        from vibey.infrastructure.engine.models.work_item_orm import WorkItemOrm

        return (
            ProjectOrm,
            EventOrm,
            EventSeqOrm,
            JobOrm,
            JobDependencyOrm,
            WorkItemOrm,
            OpenItemOrm,
            HandoffOrm,
            EngineHealthOrm,
            RotationCursorOrm,
            HumanGateOrm,
            ArtifactOrm,
            BudgetLedgerOrm,
            SchemaMigrationOrm,
            SurfaceOperationOrm,
            SurfaceDeadLetterOrm,
            JobOutboxOrm,
            LedgerSegmentOrm,
            ForgeRecordOrm,
            ForgeCaptureOrm,
            AcpSessionOrm,
            AcpSessionEventOrm,
        )

    @classmethod
    @functools.cache
    def orm_table_names(cls) -> frozenset[str]:
        return frozenset(model.__tablename__ for model in OrmModels.orm_table_models())
