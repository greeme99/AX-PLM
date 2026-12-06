#!/usr/bin/env python3
"""공유폴더 문서·도면 이관 사전 검증 및 SHA-256 체크섬 대사 CLI (표준 라이브러리 전용)."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_folder(root: Path, verify_manifest: Path | None = None) -> dict:
    files = sorted(p for p in root.rglob("*") if p.is_file())
    records = []
    by_hash: dict[str, list[str]] = {}
    total_bytes = 0
    for f in files:
        rel = f.relative_to(root).as_posix()
        digest = sha256_file(f)
        size = f.stat().st_size
        total_bytes += size
        by_hash.setdefault(digest, []).append(rel)
        records.append({"path": rel, "size_bytes": size, "sha256": digest})

    duplicates = {k: v for k, v in by_hash.items() if len(v) > 1}
    reconciliation = None
    if verify_manifest and verify_manifest.exists():
        expected = json.loads(verify_manifest.read_text(encoding="utf-8"))
        exp_map = {r["path"]: r["sha256"] for r in expected.get("records", [])}
        cur_map = {r["path"]: r["sha256"] for r in records}
        missing = sorted(set(exp_map) - set(cur_map))
        extra = sorted(set(cur_map) - set(exp_map))
        mismatched = sorted(p for p in set(exp_map) & set(cur_map) if exp_map[p] != cur_map[p])
        reconciliation = {
            "expected_count": len(exp_map),
            "actual_count": len(cur_map),
            "missing": missing,
            "extra": extra,
            "checksum_mismatches": mismatched,
            "checksum_match_rate": 100.0 if not missing and not mismatched else 0.0,
            "passed": not missing and not extra and not mismatched,
        }

    return {
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "source_dir": str(root),
        "file_count": len(records),
        "total_bytes": total_bytes,
        "duplicate_checksum_groups": len(duplicates),
        "records": records,
        "reconciliation": reconciliation,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="AX-PLM 문서·공유폴더 이관 체크섬 대사 CLI")
    parser.add_argument("source_dir", type=Path, help="스캔할 문서 폴더 경로")
    parser.add_argument("--manifest-out", type=Path, help="대사 기준 매니페스트 JSON 저장 경로")
    parser.add_argument("--verify-manifest", type=Path, help="기존 매니페스트 대비 100% 체크섬 대사")
    args = parser.parse_args()

    if not args.source_dir.is_dir():
        raise SystemExit(f"Source directory not found: {args.source_dir}")
    report = scan_folder(args.source_dir, args.verify_manifest)
    if args.manifest_out:
        args.manifest_out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {k: v for k, v in report.items() if k != "records"}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if report["reconciliation"] and not report["reconciliation"]["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
