from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import BomLine, PartMaster, PartRevision, Site, new_id
from .services import add_audit

PART_REQUIRED = {"part_number", "name", "classification", "revision"}
BOM_REQUIRED = {
    "parent_part_number",
    "parent_revision",
    "child_part_number",
    "child_revision",
    "find_number",
    "quantity",
}


class MigrationValidationError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("Migration source validation failed")
        self.errors = errors


def _clean_row(row: dict[str, Any]) -> dict[str, str]:
    return {
        str(key).strip().lower(): "" if value is None else str(value).strip()
        for key, value in row.items()
        if key is not None
    }


def read_rows(path: Path, sheet_name: str) -> list[dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            return [_clean_row(row) for row in csv.DictReader(stream)]
    if suffix == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as exc:  # pragma: no cover - dependency is present in packaged runtime
            raise RuntimeError("XLSX support requires the openpyxl package") from exc
        workbook = load_workbook(path, read_only=True, data_only=True)
        worksheet = workbook[sheet_name] if sheet_name in workbook.sheetnames else workbook.active
        rows = worksheet.iter_rows(values_only=True)
        try:
            headers = ["" if value is None else str(value) for value in next(rows)]
        except StopIteration:
            return []
        return [_clean_row(dict(zip(headers, values, strict=False))) for values in rows]
    raise ValueError(f"Unsupported migration file type: {path.suffix}")


def _require_columns(rows: list[dict[str, str]], required: set[str], source: str) -> list[str]:
    if not rows:
        return [f"{source}: no data rows"]
    missing = sorted(required - set(rows[0]))
    return [f"{source}: missing columns: {', '.join(missing)}"] if missing else []


def _source_checksum(parts: list[dict[str, str]], bom: list[dict[str, str]]) -> str:
    canonical = json.dumps(
        {"parts": parts, "bom": bom}, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _parse_attributes(value: str, row_number: int, errors: list[str]) -> dict:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        errors.append(f"parts row {row_number}: attributes_json is invalid JSON: {exc.msg}")
        return {}
    if not isinstance(parsed, dict):
        errors.append(f"parts row {row_number}: attributes_json must be a JSON object")
        return {}
    return parsed


def _assert_acyclic(adjacency: dict[str, set[str]], errors: list[str]) -> None:
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str, path: list[str]) -> None:
        if node in visiting:
            cycle_start = path.index(node)
            errors.append("BOM cycle: " + " -> ".join([*path[cycle_start:], node]))
            return
        if node in visited:
            return
        visiting.add(node)
        for child in sorted(adjacency.get(node, set())):
            visit(child, [*path, child])
        visiting.remove(node)
        visited.add(node)

    for candidate in sorted(adjacency):
        visit(candidate, [candidate])


def import_data(
    db: Session,
    parts_rows: list[dict[str, str]],
    bom_rows: list[dict[str, str]],
    *,
    actor: str,
    dry_run: bool = False,
) -> dict:
    errors = [
        *_require_columns(parts_rows, PART_REQUIRED, "parts"),
        *_require_columns(bom_rows, BOM_REQUIRED, "bom"),
    ]
    sites = {site.code.upper(): site for site in db.scalars(select(Site)).all()}
    existing_parts = {
        part.part_number.upper(): part for part in db.scalars(select(PartMaster)).all()
    }
    existing_revisions = {
        (revision.part_master.part_number.upper(), revision.revision.upper()): revision
        for revision in db.scalars(select(PartRevision)).all()
    }
    part_definitions: dict[str, tuple[str, str, str | None, str | None]] = {}
    revision_rows: dict[tuple[str, str], tuple[str | None, dict]] = {}

    for row_number, row in enumerate(parts_rows, start=2):
        part_number = row.get("part_number", "").upper()
        revision_code = row.get("revision", "").upper()
        if not part_number or not revision_code:
            errors.append(f"parts row {row_number}: part_number and revision are required")
            continue
        if not row.get("name", "").strip() or not row.get("classification", "").strip():
            errors.append(f"parts row {row_number}: name and classification are required")
        state = row.get("state", "InWork") or "InWork"
        if state != "InWork":
            errors.append(
                f"parts row {row_number}: only InWork may be imported; release requires workflow"
            )
        site_code = row.get("site_code", "").upper() or None
        if site_code and site_code not in sites:
            errors.append(f"parts row {row_number}: unknown site_code {site_code}")
        definition = (
            row.get("name", "").strip(),
            row.get("classification", "").upper(),
            sites[site_code].id if site_code in sites else None,
            row.get("project_id", "") or None,
        )
        if part_number in part_definitions and part_definitions[part_number] != definition:
            errors.append(f"parts row {row_number}: conflicting definition for {part_number}")
        part_definitions[part_number] = definition
        key = (part_number, revision_code)
        value = (
            row.get("description", "") or None,
            _parse_attributes(row.get("attributes_json", ""), row_number, errors),
        )
        if key in revision_rows and revision_rows[key] != value:
            errors.append(
                f"parts row {row_number}: conflicting revision {part_number}/{revision_code}"
            )
        revision_rows[key] = value

    for part_number, definition in part_definitions.items():
        existing = existing_parts.get(part_number)
        if (
            existing
            and (
                existing.name,
                existing.classification,
                existing.site_id,
                existing.project_id,
            )
            != definition
        ):
            errors.append(f"parts: existing master differs from source for {part_number}")

    revision_lookup = dict(existing_revisions)
    new_parts: list[PartMaster] = []
    new_revisions: list[PartRevision] = []
    for part_number, definition in sorted(part_definitions.items()):
        part = existing_parts.get(part_number)
        if part is None:
            part = PartMaster(
                id=new_id(),
                part_number=part_number,
                name=definition[0],
                classification=definition[1],
                site_id=definition[2],
                project_id=definition[3],
                created_by=actor,
            )
            existing_parts[part_number] = part
            new_parts.append(part)
        for key, revision_data in sorted(revision_rows.items()):
            if key[0] != part_number or key in revision_lookup:
                continue
            revision = PartRevision(
                id=new_id(),
                part_master_id=part.id,
                revision=key[1],
                state="InWork",
                description=revision_data[0],
                attributes=revision_data[1],
                created_by=actor,
                updated_by=actor,
            )
            revision_lookup[key] = revision
            new_revisions.append(revision)

    existing_lines = list(db.scalars(select(BomLine)).all())
    line_lookup = {(line.parent_revision_id, line.find_number): line for line in existing_lines}
    new_lines: list[BomLine] = []
    seen_source_lines: set[tuple[str, str]] = set()
    for row_number, row in enumerate(bom_rows, start=2):
        parent_key = (
            row.get("parent_part_number", "").upper(),
            row.get("parent_revision", "").upper(),
        )
        child_key = (
            row.get("child_part_number", "").upper(),
            row.get("child_revision", "").upper(),
        )
        parent = revision_lookup.get(parent_key)
        child = revision_lookup.get(child_key)
        if parent is None:
            errors.append(f"bom row {row_number}: unknown parent {parent_key[0]}/{parent_key[1]}")
        if child is None:
            errors.append(f"bom row {row_number}: unknown child {child_key[0]}/{child_key[1]}")
        find_number = row.get("find_number", "")
        if not find_number:
            errors.append(f"bom row {row_number}: find_number is required")
        try:
            quantity = Decimal(row.get("quantity", ""))
            if quantity <= 0:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            errors.append(f"bom row {row_number}: quantity must be greater than zero")
            continue
        if parent is None or child is None or not find_number:
            continue
        source_key = (parent.id, find_number)
        if source_key in seen_source_lines:
            errors.append(f"bom row {row_number}: duplicate find number {find_number} for parent")
            continue
        seen_source_lines.add(source_key)
        unit = row.get("unit", "EA").upper() or "EA"
        existing = line_lookup.get(source_key)
        if existing:
            if (
                existing.child_revision_id != child.id
                or Decimal(existing.quantity) != quantity
                or existing.unit != unit
            ):
                errors.append(f"bom row {row_number}: existing BOM line differs from source")
            continue
        line = BomLine(
            id=new_id(),
            parent_revision_id=parent.id,
            child_revision_id=child.id,
            find_number=find_number,
            quantity=quantity,
            unit=unit,
            reference_designators=row.get("reference_designators", "") or None,
            created_by=actor,
        )
        new_lines.append(line)
        line_lookup[source_key] = line

    adjacency: dict[str, set[str]] = defaultdict(set)
    for line in [*existing_lines, *new_lines]:
        adjacency[line.parent_revision_id].add(line.child_revision_id)
    _assert_acyclic(adjacency, errors)
    if errors:
        raise MigrationValidationError(sorted(set(errors)))

    report = {
        "status": "validated" if dry_run else "committed",
        "generated_at": datetime.now(UTC).isoformat(),
        "source_checksum_sha256": _source_checksum(parts_rows, bom_rows),
        "source": {"part_revision_rows": len(parts_rows), "bom_rows": len(bom_rows)},
        "created": {
            "part_masters": len(new_parts),
            "part_revisions": len(new_revisions),
            "bom_lines": len(new_lines),
        },
        "reused": {
            "part_masters": len(part_definitions) - len(new_parts),
            "part_revisions": len(revision_rows) - len(new_revisions),
            "bom_lines": len(bom_rows) - len(new_lines),
        },
    }
    if dry_run:
        return report

    try:
        db.add_all([*new_parts, *new_revisions, *new_lines])
        for entity_type, entities in (
            ("PartMaster", new_parts),
            ("PartRevision", new_revisions),
            ("BomLine", new_lines),
        ):
            for entity in entities:
                add_audit(
                    db,
                    actor=actor,
                    action="migration.created",
                    entity_type=entity_type,
                    entity_id=entity.id,
                    after={"source_checksum_sha256": report["source_checksum_sha256"]},
                    reason="Controlled data migration",
                    correlation_id=f"migration:{report['source_checksum_sha256'][:16]}",
                )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate and import AX-PLM Part/BOM data")
    parser.add_argument("--parts", type=Path, required=True, help="parts CSV or XLSX")
    parser.add_argument("--bom", type=Path, required=True, help="BOM CSV or XLSX")
    parser.add_argument("--actor", required=True, help="account recorded in the audit trail")
    parser.add_argument("--report", type=Path, required=True, help="reconciliation JSON output")
    parser.add_argument("--dry-run", action="store_true", help="validate without writing data")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        parts_rows = read_rows(args.parts, "parts")
        bom_rows = read_rows(args.bom, "bom")
        with SessionLocal() as db:
            report = import_data(db, parts_rows, bom_rows, actor=args.actor, dry_run=args.dry_run)
        exit_code = 0
    except (MigrationValidationError, OSError, RuntimeError, SQLAlchemyError, ValueError) as exc:
        report = {
            "status": "failed",
            "generated_at": datetime.now(UTC).isoformat(),
            "errors": getattr(exc, "errors", [str(exc)]),
        }
        exit_code = 2
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    json.dump(report, sys.stdout, ensure_ascii=False, indent=2)
    print()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
