#!/usr/bin/env python3
"""ADR-004 Contract-First OpenAPI 3.1 static validator for AX-PLM."""
from __future__ import annotations

import pathlib
import sys

import yaml

SPEC_PATH = pathlib.Path(__file__).resolve().parent.parent / "domains/core/contracts/openapi.yaml"


def main() -> int:
    doc = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    assert doc.get("openapi") == "3.1.0", f"Expected OpenAPI 3.1.0, got {doc.get('openapi')}"

    refs: list[str] = []

    def walk(obj: object) -> None:
        if isinstance(obj, dict):
            if "$ref" in obj and isinstance(obj["$ref"], str):
                refs.append(obj["$ref"])
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)

    walk(doc)
    for ref in refs:
        assert ref.startswith("#/"), f"External $ref forbidden: {ref}"
        cur: object = doc
        for part in ref[2:].split("/"):
            assert isinstance(cur, dict) and part in cur, f"Broken $ref: {ref}"
            cur = cur[part]

    ops: list[str] = []
    writes = 0
    missing_idem: list[str] = []
    for path, item in doc.get("paths", {}).items():
        for method, op in item.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            op_id = op.get("operationId")
            assert op_id, f"Missing operationId on {method.upper()} {path}"
            ops.append(op_id)
            if method in ("post", "put", "patch", "delete"):
                writes += 1
                params = [p.get("$ref", "") for p in op.get("parameters", []) if isinstance(p, dict)]
                if "#/components/parameters/IdempotencyKey" not in params:
                    missing_idem.append(f"{method.upper()} {path}")

    assert len(ops) == len(set(ops)), "Duplicate operationId detected"
    assert not missing_idem, f"Write operations missing Idempotency-Key: {missing_idem}"

    ver = doc["info"]["version"]
    print(f"OPENAPI_CONTRACT_OK version={ver} ops={len(ops)} writes={writes} refs={len(refs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
