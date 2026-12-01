from pathlib import Path

import pytest

from axplm.db_migrate import normalize_database_url, plan_migrations

MIGRATIONS = [
    ("0001_initial", Path("0001_initial.sql")),
    ("0002_documents", Path("0002_documents.sql")),
    ("0003_outbox_delivery", Path("0003_outbox_delivery.sql")),
    ("0004_file_upload_sessions", Path("0004_file_upload_sessions.sql")),
    ("0005_digital_thread_approvals", Path("0005_digital_thread_approvals.sql")),
]


def test_migration_plan_skips_only_contiguous_applied_versions():
    pending = plan_migrations(MIGRATIONS, {"0001_initial"})
    assert [version for version, _ in pending] == [
        "0002_documents",
        "0003_outbox_delivery",
        "0004_file_upload_sessions",
        "0005_digital_thread_approvals",
    ]


def test_migration_plan_rejects_history_gap_and_unknown_version():
    with pytest.raises(ValueError, match="gap"):
        plan_migrations(MIGRATIONS, {"0002_documents"})
    with pytest.raises(ValueError, match="unknown"):
        plan_migrations(MIGRATIONS, {"9999_future"})


def test_migration_runner_normalizes_sqlalchemy_postgresql_url():
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@db/axplm")
        == "postgresql://user:pass@db/axplm"
    )
    with pytest.raises(ValueError, match="PostgreSQL"):
        normalize_database_url("sqlite:///axplm.db")
