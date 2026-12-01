from __future__ import annotations

import argparse
import re
from pathlib import Path

import psycopg

from .config import get_settings

VERSION_PATTERN = re.compile(r"^(\d{4}_[a-z0-9_]+)\.sql$")


def discover_migrations(directory: Path) -> list[tuple[str, Path]]:
    migrations = []
    for path in sorted(directory.glob("*.sql")):
        match = VERSION_PATTERN.match(path.name)
        if not match:
            raise ValueError(f"Invalid migration filename: {path.name}")
        migrations.append((match.group(1), path))
    if not migrations:
        raise ValueError(f"No migration files found in {directory}")
    return migrations


def plan_migrations(
    migrations: list[tuple[str, Path]], applied_versions: set[str]
) -> list[tuple[str, Path]]:
    known = {version for version, _ in migrations}
    unknown = sorted(applied_versions - known)
    if unknown:
        raise ValueError("Database contains unknown migration versions: " + ", ".join(unknown))
    pending_started = False
    pending = []
    for version, path in migrations:
        if version in applied_versions:
            if pending_started:
                raise ValueError(f"Migration history has a gap before applied version {version}")
            continue
        pending_started = True
        pending.append((version, path))
    return pending


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql+psycopg://"):
        return database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    if database_url.startswith(("postgresql://", "postgres://")):
        return database_url
    raise ValueError("Database migration runner requires a PostgreSQL URL")


def read_applied_versions(connection: psycopg.Connection) -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT to_regclass('public.schema_migrations')")
        if cursor.fetchone()[0] is None:
            return set()
        cursor.execute("SELECT version FROM schema_migrations ORDER BY version")
        return {row[0] for row in cursor.fetchall()}


def apply_migrations(database_url: str, directory: Path, *, dry_run: bool = False) -> list[str]:
    migrations = discover_migrations(directory)
    with psycopg.connect(normalize_database_url(database_url), autocommit=True) as connection:
        pending = plan_migrations(migrations, read_applied_versions(connection))
        if dry_run:
            return [version for version, _ in pending]
        applied = []
        for version, path in pending:
            sql = path.read_text(encoding="utf-8")
            with connection.cursor() as cursor:
                cursor.execute(sql, prepare=False)
            recorded = read_applied_versions(connection)
            if version not in recorded:
                raise RuntimeError(f"Migration {version} did not record itself")
            applied.append(version)
        return applied


def build_parser() -> argparse.ArgumentParser:
    default_directory = Path(__file__).resolve().parents[2] / "migrations"
    parser = argparse.ArgumentParser(description="Apply pending AX-PLM PostgreSQL migrations")
    parser.add_argument(
        "--database-url", default=get_settings().database_url, help="target PostgreSQL URL"
    )
    parser.add_argument("--directory", type=Path, default=default_directory)
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        applied = apply_migrations(args.database_url, args.directory, dry_run=args.dry_run)
    except (OSError, RuntimeError, ValueError, psycopg.Error) as exc:
        print(f"migration failed: {exc}")
        return 2
    action = "pending" if args.dry_run else "applied"
    print(f"{action} migrations: {', '.join(applied) if applied else 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
