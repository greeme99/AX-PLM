import csv

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select

from axplm.database import SessionLocal
from axplm.migration import MigrationValidationError, import_data, read_rows
from axplm.models import AuditEvent, BomLine, PartMaster, PartRevision


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def sample_rows():
    parts = [
        {
            "part_number": "MIG-TOP",
            "name": "Migrated assembly",
            "classification": "ASSEMBLY",
            "revision": "A",
            "attributes_json": '{"legacy_id":"100"}',
        },
        {
            "part_number": "MIG-CHILD",
            "name": "Migrated component",
            "classification": "ELECTRONIC",
            "revision": "A",
            "attributes_json": '{"legacy_id":"200"}',
        },
    ]
    bom = [
        {
            "parent_part_number": "MIG-TOP",
            "parent_revision": "A",
            "child_part_number": "MIG-CHILD",
            "child_revision": "A",
            "find_number": "0010",
            "quantity": "2",
            "unit": "EA",
        }
    ]
    return parts, bom


def test_csv_migration_dry_run_commit_and_idempotent_replay(tmp_path):
    parts, bom = sample_rows()
    parts_file = tmp_path / "parts.csv"
    bom_file = tmp_path / "bom.csv"
    write_csv(parts_file, parts)
    write_csv(bom_file, bom)

    loaded_parts = read_rows(parts_file, "parts")
    loaded_bom = read_rows(bom_file, "bom")
    with SessionLocal() as db:
        dry_run = import_data(db, loaded_parts, loaded_bom, actor="migration-test", dry_run=True)
        assert dry_run["status"] == "validated"
        assert db.scalar(select(func.count(PartMaster.id))) == 0

    with SessionLocal() as db:
        report = import_data(db, loaded_parts, loaded_bom, actor="migration-test")
        assert report["created"] == {
            "part_masters": 2,
            "part_revisions": 2,
            "bom_lines": 1,
        }
        assert db.scalar(select(func.count(PartMaster.id))) == 2
        assert db.scalar(select(func.count(PartRevision.id))) == 2
        assert db.scalar(select(func.count(BomLine.id))) == 1
        assert db.scalar(select(func.count(AuditEvent.id))) == 5

    with SessionLocal() as db:
        replay = import_data(db, loaded_parts, loaded_bom, actor="migration-test")
        assert replay["created"] == {
            "part_masters": 0,
            "part_revisions": 0,
            "bom_lines": 0,
        }


def test_migration_rejects_bom_cycle_without_writes():
    parts, bom = sample_rows()
    bom.append(
        {
            "parent_part_number": "MIG-CHILD",
            "parent_revision": "A",
            "child_part_number": "MIG-TOP",
            "child_revision": "A",
            "find_number": "0010",
            "quantity": "1",
            "unit": "EA",
        }
    )
    with SessionLocal() as db, pytest.raises(MigrationValidationError) as error:
        import_data(db, parts, bom, actor="migration-test")
    assert any("BOM cycle" in message for message in error.value.errors)
    with SessionLocal() as db:
        assert db.scalar(select(func.count(PartMaster.id))) == 0


def test_xlsx_reader_uses_named_sheet(tmp_path):
    workbook = Workbook()
    active = workbook.active
    active.title = "ignored"
    active.append(["wrong"])
    sheet = workbook.create_sheet("parts")
    sheet.append(["part_number", "name", "classification", "revision"])
    sheet.append(["XLSX-100", "Workbook Part", "ELECTRONIC", "A"])
    path = tmp_path / "parts.xlsx"
    workbook.save(path)

    rows = read_rows(path, "parts")
    assert rows == [
        {
            "part_number": "XLSX-100",
            "name": "Workbook Part",
            "classification": "ELECTRONIC",
            "revision": "A",
        }
    ]
