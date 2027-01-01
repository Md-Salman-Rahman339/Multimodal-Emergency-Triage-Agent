"""SQLite storage schema, helpers, repositories and audit persistence."""

from __future__ import annotations

from triage.storage.audit import SQLiteAuditRepository, append_audit_event
from triage.storage.db import (
    SCHEMA_PATH,
    SCHEMA_VERSION,
    connect,
    format_utc_timestamp,
    get_schema_sql,
    get_schema_version,
    init_db,
    transaction,
    utc_now,
)
from triage.storage.repository import (
    ProtocolChunkRecord,
    ProtocolDocumentRecord,
    RecommendationHospitalRecord,
    RecommendationSourceRecord,
    SQLiteAmbulanceRepository,
    SQLiteCaseRepository,
    SQLiteHospitalRepository,
    SQLiteProtocolRepository,
    SQLiteRecommendationRepository,
    SQLiteReviewRepository,
    SQLiteRouteRepository,
    StoredRoute,
)
from triage.storage.seed import (
    SeedBundle,
    SeedDataError,
    database_has_resources,
    ensure_seeded_database,
    load_seed_data,
    seed_database,
)

__all__ = [
    "SCHEMA_PATH",
    "SCHEMA_VERSION",
    "ProtocolChunkRecord",
    "ProtocolDocumentRecord",
    "RecommendationHospitalRecord",
    "RecommendationSourceRecord",
    "SQLiteAmbulanceRepository",
    "SQLiteAuditRepository",
    "SQLiteCaseRepository",
    "SQLiteHospitalRepository",
    "SQLiteProtocolRepository",
    "SQLiteRecommendationRepository",
    "SQLiteReviewRepository",
    "SQLiteRouteRepository",
    "SeedBundle",
    "SeedDataError",
    "StoredRoute",
    "append_audit_event",
    "connect",
    "database_has_resources",
    "ensure_seeded_database",
    "format_utc_timestamp",
    "get_schema_sql",
    "get_schema_version",
    "init_db",
    "load_seed_data",
    "seed_database",
    "transaction",
    "utc_now",
]
