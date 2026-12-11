# PLM-08 — PLM-07 이후 증분 개발 내용 (B-08 Redline 변경 사양 확장)

- 기준 커밋: `3781b27` (PLM-07 갱신 이후 코드 기준선)
- 결과 커밋: `0c969f3` (현재 로컬 HEAD, 5개 논리 커밋)
- 푸시 상태: 로컬 커밋 13개(`74a4365`~`0c969f3`: PLM-02~07 스냅샷·검색 범위 수정 8개 + 본 증분 5개) 모두 미푸시. 원격 쓰기 권한(HTTP 403) 해소 전까지 푸시 보류
- 증분: BOM Redline 변경 사양 확장 — 효력일·참조지정자 비교, Find Number 재배번(`moved`) 감지, 릴리스 리비전 직접 비교, ECO 상세에서 Redline 열기, CSV 내보내기
- 스키마: `0011_baseline_line_spec.sql` — `bom_baseline_lines`에 `reference_designators`, `effective_from`, `effective_to`, `spec_recorded` 추가. 기존 기준선은 `spec_recorded=false`라 해당 필드를 비교하지 않음. 체크섬 입력은 변경 없음
- API 추가: `GET /api/v1/bom-baselines/{a}/compare/{b}/export.csv`, `GET /api/v1/revisions/{a}/compare/{b}`, `GET /api/v1/revisions/{a}/compare/{b}/export.csv`. 기존 비교 응답 필드는 유지, `counts.moved`와 `previous_find_number`만 추가
- 보안: 상위 두 품목 `enforce_part_scope`, 범위 밖 하위 품목은 비교·CSV에서 제외, CSV 수식 주입 방어. 초안 리비전 비교는 409 `REVISION_NOT_RELEASED`
- 검증: API 37개(신규 6), Web 9개(신규 2), Chrome E2E 38개(신규 11) 통과. 변경 파일 Ruff·TypeScript·빌드 통과. Chrome E2E는 하위 품목 범위 제외 수정 전 실행 결과
- 제한 및 후속
  - 독립 `reviewer` 결과는 미수신. 도착 시 별도 수정 커밋으로 반영
  - 부재와 범위 밖 404의 `code` 차이(`REVISION_NOT_FOUND`/`PART_NOT_FOUND`)는 파일 전반의 기존 패턴이라 일괄 정책으로 후속 처리
  - XLSX 내보내기·다단계 하위 BOM 비교는 제외
  - `main.py` 기존 import 순서 I001 1건과 `services.py` `explode_bom` 포맷은 무관한 기존 사항
  - 게이트 01(실제 구성요소 통합)은 이 PC에 Docker가 없어 미실행. B-PC에서 `./scripts/run-compose-integration.ps1` 실행과 PASS 로그 보존을 요청
- B-PC 적용: 마이그레이션 `0011`을 순서대로 적용하고 API·Web 시험을 재실행해 확인
- 변경 파일은 기준 커밋 이후 unified diff이며 신규 파일은 마이그레이션 1개, 시험 2개, 컴포넌트 1개

## 변경 파일 목록

- 신규: `apps/api/migrations/0011_baseline_line_spec.sql`
- 신규: `apps/api/tests/test_redline.py`
- 신규: `apps/web/src/components/RedlinePanel.tsx`
- 신규: `apps/web/src/components/RedlinePanel.test.tsx`
- 수정: `apps/api/src/axplm/main.py`
- 수정: `apps/api/src/axplm/models.py`
- 수정: `apps/api/src/axplm/schemas.py`
- 수정: `apps/api/src/axplm/services.py`
- 수정: `apps/web/src/api.ts`
- 수정: `apps/web/src/types.ts`
- 수정: `apps/web/src/pages/ChangeWorkspace.tsx`
- 수정: `apps/web/src/pages/PartWorkspace.tsx`
- 수정: `scripts/e2e-browser.mjs`
- 수정: `domains/core/checklist.md`
- 수정: `domains/core/context-notes.md`

## 수정 파일 증분

````diff
diff --git a/apps/api/migrations/0011_baseline_line_spec.sql b/apps/api/migrations/0011_baseline_line_spec.sql
new file mode 100644
index 0000000..705690d
--- /dev/null
+++ b/apps/api/migrations/0011_baseline_line_spec.sql
@@ -0,0 +1,11 @@
+BEGIN;
+
+ALTER TABLE bom_baseline_lines
+    ADD COLUMN IF NOT EXISTS reference_designators text,
+    ADD COLUMN IF NOT EXISTS effective_from timestamptz,
+    ADD COLUMN IF NOT EXISTS effective_to timestamptz,
+    ADD COLUMN IF NOT EXISTS spec_recorded boolean NOT NULL DEFAULT false;
+
+INSERT INTO schema_migrations(version) VALUES ('0011_baseline_line_spec');
+
+COMMIT;
diff --git a/apps/api/src/axplm/main.py b/apps/api/src/axplm/main.py
index 63b9fd2..b615b61 100644
--- a/apps/api/src/axplm/main.py
+++ b/apps/api/src/axplm/main.py
@@ -1,6 +1,9 @@
 from __future__ import annotations
 
+import csv
 import hashlib
+import io
+import json
 from contextlib import asynccontextmanager
 from datetime import UTC, datetime, timedelta
 from uuid import uuid4
@@ -491,16 +494,124 @@ def get_bom_explosion(
     return enrich_bom_nodes(db, nodes, direction="downstream")
 
 
-@app.get(
-    "/api/v1/bom-baselines/{baseline_id}/compare/{comparison_baseline_id}",
-    response_model=BomRedlineRead,
-    tags=["bom"],
-)
-def compare_bom_baselines(
-    baseline_id: str,
-    comparison_baseline_id: str,
-    db: Session = Depends(get_db),
-    principal: Principal = Depends(get_principal),
+CSV_COLUMNS = ("find_number", "previous_find_number", "change", "changed_fields", "before", "after")
+
+
+def _iso(value: datetime | None) -> str | None:
+    return value.isoformat() if value else None
+
+
+def _child_in_scope(principal: Principal, db: Session, line) -> bool:
+    """범위 밖 하위 품목은 filter_bom_scope와 같이 비교에서 제외한다."""
+    try:
+        enforce_part_scope(principal, get_revision_or_404(db, line.child_revision_id).part_master)
+    except DomainError:
+        return False
+    return True
+
+
+def _redline_line(db: Session, line, *, spec_recorded: bool) -> dict:
+    child = db.get(PartRevision, line.child_revision_id)
+    data = {
+        "child_revision_id": line.child_revision_id,
+        "quantity": str(line.quantity),
+        "unit": line.unit,
+        "alternate_group": line.alternate_group,
+        "alternate_priority": line.alternate_priority,
+        "part_number": child.part_master.part_number,
+        "revision": child.revision,
+    }
+    if spec_recorded:
+        data["reference_designators"] = line.reference_designators
+        data["effective_from"] = _iso(line.effective_from)
+        data["effective_to"] = _iso(line.effective_to)
+    return data
+
+
+def build_redline(before: dict[str, dict], after: dict[str, dict]) -> dict:
+    """Find Number 기준 비교. 같은 하위 리비전이 번호만 바뀌면 moved로 합친다."""
+    added = {key: after[key] for key in after.keys() - before.keys()}
+    removed = {key: before[key] for key in before.keys() - after.keys()}
+    moves: dict[str, str] = {}
+    for new_key in sorted(added):
+        for old_key in sorted(removed):
+            if removed[old_key]["child_revision_id"] == added[new_key]["child_revision_id"]:
+                moves[new_key] = old_key
+                del removed[old_key]
+                break
+    moved_sources = set(moves.values())
+    redline = []
+    for find_number in sorted(before.keys() | after.keys()):
+        old, new = before.get(find_number), after.get(find_number)
+        previous = moves.get(find_number)
+        if find_number in moved_sources:
+            continue
+        if previous is not None:
+            old, change = before[previous], "moved"
+        elif find_number in added:
+            change = "added"
+        elif find_number in removed:
+            change = "removed"
+        elif old == new:
+            continue
+        else:
+            change = "modified"
+        if change in ("added", "removed"):
+            fields = sorted(set(old or {}) | set(new or {}))
+        else:
+            # 한쪽이 참조지정자·효력일을 기록하지 않았으면 그 필드는 비교하지 않는다.
+            fields = sorted(key for key in old if key in new and old[key] != new[key])
+            if change == "moved":
+                fields = sorted([*fields, "find_number"])
+            elif not fields:
+                continue
+        redline.append(
+            {
+                "find_number": find_number,
+                "previous_find_number": previous,
+                "change": change,
+                "changed_fields": fields,
+                "before": old,
+                "after": new,
+            }
+        )
+    counts = {
+        name: sum(1 for item in redline if item["change"] == name)
+        for name in ("added", "removed", "modified", "moved")
+    }
+    return {"items": redline, "counts": counts}
+
+
+def _csv_cell(value) -> str:
+    text = "" if value is None else str(value)
+    # 스프레드시트 수식 주입 방지
+    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
+
+
+def redline_csv(redline: dict) -> Response:
+    buffer = io.StringIO()
+    writer = csv.writer(buffer)
+    writer.writerow(CSV_COLUMNS)
+    for item in redline["items"]:
+        writer.writerow(
+            [
+                _csv_cell(item["find_number"]),
+                _csv_cell(item["previous_find_number"]),
+                _csv_cell(item["change"]),
+                _csv_cell(",".join(item["changed_fields"])),
+                _csv_cell(json.dumps(item["before"], ensure_ascii=False) if item["before"] else ""),
+                _csv_cell(json.dumps(item["after"], ensure_ascii=False) if item["after"] else ""),
+            ]
+        )
+    return Response(
+        content="﻿" + buffer.getvalue(),
+        media_type="text/csv; charset=utf-8",
+        headers={"Content-Disposition": 'attachment; filename="bom-redline.csv"'},
+    )
+
+
+def baseline_redline(
+    db: Session, principal: Principal, baseline_id: str, comparison_baseline_id: str
 ) -> dict:
     baseline = db.get(BomBaseline, baseline_id)
     comparison = db.get(BomBaseline, comparison_baseline_id)
@@ -518,50 +629,97 @@ def compare_bom_baselines(
             .order_by(BomBaselineLine.find_number)
         ).all()
         return {
-            line.find_number: {
-                "child_revision_id": line.child_revision_id,
-                "quantity": str(line.quantity),
-                "unit": line.unit,
-                "alternate_group": line.alternate_group,
-                "alternate_priority": line.alternate_priority,
-                "part_number": db.get(PartRevision, line.child_revision_id).part_master.part_number,
-                "revision": db.get(PartRevision, line.child_revision_id).revision,
-            }
+            line.find_number: _redline_line(db, line, spec_recorded=line.spec_recorded)
             for line in lines
+            if _child_in_scope(principal, db, line)
         }
 
-    before = keyed(baseline)
-    after = keyed(comparison)
-    redline = []
-    for find_number in sorted(before.keys() | after.keys()):
-        old, new = before.get(find_number), after.get(find_number)
-        if old == new:
-            continue
-        change = "added" if old is None else "removed" if new is None else "modified"
-        fields = (
-            sorted(set(old or {}) | set(new or {}))
-            if old is None or new is None
-            else sorted(key for key in old if old[key] != new[key])
-        )
-        redline.append(
-            {
-                "find_number": find_number,
-                "change": change,
-                "changed_fields": fields,
-                "before": old,
-                "after": new,
-            }
-        )
-    counts = {
-        name: sum(1 for item in redline if item["change"] == name)
-        for name in ("added", "removed", "modified")
-    }
-    return {
-        "baseline_id": baseline.id,
-        "comparison_baseline_id": comparison.id,
-        "items": redline,
-        "counts": counts,
-    }
+    result = build_redline(keyed(baseline), keyed(comparison))
+    return {"baseline_id": baseline.id, "comparison_baseline_id": comparison.id, **result}
+
+
+def revision_redline(
+    db: Session, principal: Principal, revision_id: str, comparison_revision_id: str
+) -> dict:
+    revisions = [get_revision_or_404(db, item) for item in (revision_id, comparison_revision_id)]
+    for revision in revisions:
+        enforce_part_scope(principal, revision.part_master)
+    for revision in revisions:
+        if revision.state not in ("Released", "Superseded"):
+            raise DomainError(
+                "REVISION_NOT_RELEASED",
+                "Only released revisions can be compared",
+                status_code=409,
+            )
+
+    def keyed(revision: PartRevision) -> dict[str, dict]:
+        lines = db.scalars(
+            select(BomLine)
+            .where(BomLine.parent_revision_id == revision.id)
+            .order_by(BomLine.find_number)
+        ).all()
+        return {
+            line.find_number: _redline_line(db, line, spec_recorded=True)
+            for line in lines
+            if _child_in_scope(principal, db, line)
+        }
+
+    result = build_redline(keyed(revisions[0]), keyed(revisions[1]))
+    return {"revision_id": revisions[0].id, "comparison_revision_id": revisions[1].id, **result}
+
+
+@app.get(
+    "/api/v1/bom-baselines/{baseline_id}/compare/{comparison_baseline_id}",
+    response_model=BomRedlineRead,
+    tags=["bom"],
+)
+def compare_bom_baselines(
+    baseline_id: str,
+    comparison_baseline_id: str,
+    db: Session = Depends(get_db),
+    principal: Principal = Depends(get_principal),
+) -> dict:
+    return baseline_redline(db, principal, baseline_id, comparison_baseline_id)
+
+
+@app.get(
+    "/api/v1/bom-baselines/{baseline_id}/compare/{comparison_baseline_id}/export.csv",
+    tags=["bom"],
+)
+def export_bom_baseline_redline(
+    baseline_id: str,
+    comparison_baseline_id: str,
+    db: Session = Depends(get_db),
+    principal: Principal = Depends(get_principal),
+) -> Response:
+    return redline_csv(baseline_redline(db, principal, baseline_id, comparison_baseline_id))
+
+
+@app.get(
+    "/api/v1/revisions/{revision_id}/compare/{comparison_revision_id}",
+    response_model=BomRedlineRead,
+    tags=["bom"],
+)
+def compare_revisions(
+    revision_id: str,
+    comparison_revision_id: str,
+    db: Session = Depends(get_db),
+    principal: Principal = Depends(get_principal),
+) -> dict:
+    return revision_redline(db, principal, revision_id, comparison_revision_id)
+
+
+@app.get(
+    "/api/v1/revisions/{revision_id}/compare/{comparison_revision_id}/export.csv",
+    tags=["bom"],
+)
+def export_revision_redline(
+    revision_id: str,
+    comparison_revision_id: str,
+    db: Session = Depends(get_db),
+    principal: Principal = Depends(get_principal),
+) -> Response:
+    return redline_csv(revision_redline(db, principal, revision_id, comparison_revision_id))
 
 
 @app.get(
diff --git a/apps/api/src/axplm/models.py b/apps/api/src/axplm/models.py
index aba080f..99e1484 100644
--- a/apps/api/src/axplm/models.py
+++ b/apps/api/src/axplm/models.py
@@ -307,6 +307,11 @@ class BomBaselineLine(Base):
     unit: Mapped[str] = mapped_column(String(16), nullable=False)
     alternate_group: Mapped[str | None] = mapped_column(String(100), nullable=True)
     alternate_priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
+    reference_designators: Mapped[str | None] = mapped_column(Text, nullable=True)
+    effective_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
+    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
+    # 0011 이전 기준선은 False: 참조지정자·효력일을 기록하지 않아 비교에서 제외한다.
+    spec_recorded: Mapped[bool] = mapped_column(default=False, nullable=False)
 
     baseline: Mapped[BomBaseline] = relationship(back_populates="lines")
 
diff --git a/apps/api/src/axplm/schemas.py b/apps/api/src/axplm/schemas.py
index ec16206..d4f9ed5 100644
--- a/apps/api/src/axplm/schemas.py
+++ b/apps/api/src/axplm/schemas.py
@@ -150,14 +150,17 @@ class BomNode(BaseModel):
 class BomRedlineItem(BaseModel):
     find_number: str
     change: str
+    previous_find_number: str | None = None
     changed_fields: list[str] = Field(default_factory=list)
     before: dict | None = None
     after: dict | None = None
 
 
 class BomRedlineRead(BaseModel):
-    baseline_id: str
-    comparison_baseline_id: str
+    baseline_id: str | None = None
+    comparison_baseline_id: str | None = None
+    revision_id: str | None = None
+    comparison_revision_id: str | None = None
     items: list[BomRedlineItem]
     counts: dict[str, int]
 
diff --git a/apps/api/src/axplm/services.py b/apps/api/src/axplm/services.py
index 9a34a21..4af2a66 100644
--- a/apps/api/src/axplm/services.py
+++ b/apps/api/src/axplm/services.py
@@ -1138,8 +1138,12 @@ def _release_eco(
                 unit=item["unit"],
                 alternate_group=item["alternate_group"],
                 alternate_priority=item["alternate_priority"],
+                reference_designators=line.reference_designators,
+                effective_from=line.effective_from,
+                effective_to=line.effective_to,
+                spec_recorded=True,
             )
-            for item in snapshot
+            for item, line in zip(snapshot, lines, strict=True)
         ]
         db.add(baseline)
         db.flush()
diff --git a/apps/api/tests/test_redline.py b/apps/api/tests/test_redline.py
new file mode 100644
index 0000000..9c758f3
--- /dev/null
+++ b/apps/api/tests/test_redline.py
@@ -0,0 +1,223 @@
+from sqlalchemy import select
+
+from axplm.database import SessionLocal
+from axplm.models import BomBaseline, BomBaselineLine
+
+
+def make_part(client, headers, number, revision="A", **extra):
+    part = client.post(
+        "/api/v1/parts",
+        headers=headers,
+        json={"part_number": number, "name": number, "classification": "ELECTRONIC", **extra},
+    )
+    assert part.status_code == 201, part.text
+    created = client.post(
+        f"/api/v1/parts/{part.json()['id']}/revisions",
+        headers=headers,
+        json={"revision": revision},
+    )
+    assert created.status_code == 201, created.text
+    return part.json(), created.json()
+
+
+def add_line(client, headers, parent, child, find_number, **extra):
+    response = client.post(
+        f"/api/v1/revisions/{parent['id']}/bom-lines",
+        headers=headers,
+        json={
+            "child_revision_id": child["id"],
+            "find_number": find_number,
+            "quantity": "1",
+            **extra,
+        },
+    )
+    assert response.status_code == 201, response.text
+
+
+def release(client, headers, revision, number):
+    transition = client.post(
+        f"/api/v1/revisions/{revision['id']}/transitions",
+        headers={**headers, "If-Match": '"1"'},
+        json={"target_state": "Review", "reason": "ready"},
+    )
+    assert transition.status_code == 200, transition.text
+    change = client.post(
+        "/api/v1/changes",
+        headers=headers,
+        json={
+            "change_number": number,
+            "change_type": "ECO",
+            "title": number,
+            "reason": "release",
+            "affected_revision_ids": [revision["id"]],
+        },
+    ).json()
+    version = 1
+    for index, state in enumerate(
+        ["ImpactAnalysis", "Approval", "Scheduled", "Implemented", "Released"], start=1
+    ):
+        response = client.post(
+            f"/api/v1/changes/{change['id']}/transitions",
+            headers={**headers, "If-Match": f'"{version}"', "Idempotency-Key": f"{number}-{index}"},
+            json={"target_state": state, "reason": state},
+        )
+        assert response.status_code == 200, response.text
+        version += 1
+        if state == "Approval":
+            approval = client.get("/api/v1/approvals/inbox", headers=headers).json()[0]
+            decided = client.post(
+                f"/api/v1/approvals/{approval['id']}/decisions",
+                headers={**headers, "If-Match": '"1"', "Idempotency-Key": f"{number}-approve"},
+                json={"decision": "Approve", "reason": "approved"},
+            )
+            assert decided.status_code == 200, decided.text
+
+
+def released_pair(client, headers, find_number_c3="0030", project_id=None, site_id=None):
+    extra = {k: v for k, v in {"project_id": project_id, "site_id": site_id}.items() if v}
+    _, c1 = make_part(client, headers, "RL-C1")
+    _, c2 = make_part(client, headers, "RL-C2")
+    _, c3 = make_part(client, headers, "RL-C3")
+    _, c4 = make_part(client, headers, "RL-C4")
+    part, rev_a = make_part(client, headers, "RL-ASM", **extra)
+    add_line(client, headers, rev_a, c1, "0010", reference_designators="R1")
+    add_line(client, headers, rev_a, c2, "0020")
+    add_line(client, headers, rev_a, c3, find_number_c3)
+    release(client, headers, rev_a, "ECO-RL-A")
+
+    rev_b = client.post(
+        f"/api/v1/parts/{part['id']}/revisions", headers=headers, json={"revision": "B"}
+    ).json()
+    add_line(
+        client,
+        headers,
+        rev_b,
+        c1,
+        "0010",
+        reference_designators="R1,R2",
+        effective_from="2026-01-01T00:00:00Z",
+    )
+    add_line(client, headers, rev_b, c2, "0025")
+    add_line(client, headers, rev_b, c4, "0040")
+    release(client, headers, rev_b, "ECO-RL-B")
+    return rev_a, rev_b
+
+
+def by_find(result):
+    return {item["find_number"]: item for item in result["items"]}
+
+
+def test_revision_compare_reports_spec_changes_moves_adds_and_removals(client, admin_headers):
+    rev_a, rev_b = released_pair(client, admin_headers)
+
+    response = client.get(
+        f"/api/v1/revisions/{rev_a['id']}/compare/{rev_b['id']}", headers=admin_headers
+    )
+
+    assert response.status_code == 200, response.text
+    result = response.json()
+    items = by_find(result)
+    assert items["0010"]["change"] == "modified"
+    assert items["0010"]["changed_fields"] == ["effective_from", "reference_designators"]
+    assert items["0025"]["change"] == "moved"
+    assert items["0025"]["previous_find_number"] == "0020"
+    assert items["0025"]["changed_fields"] == ["find_number"]
+    assert items["0030"]["change"] == "removed"
+    assert items["0040"]["change"] == "added"
+    assert "0020" not in items
+    assert result["counts"] == {"added": 1, "removed": 1, "modified": 1, "moved": 1}
+
+
+def test_revision_compare_rejects_draft_revisions(client, admin_headers):
+    rev_a, _ = released_pair(client, admin_headers)
+    _, draft = make_part(client, admin_headers, "RL-DRAFT")
+
+    response = client.get(
+        f"/api/v1/revisions/{rev_a['id']}/compare/{draft['id']}", headers=admin_headers
+    )
+
+    assert response.status_code == 409
+    assert response.json()["code"] == "REVISION_NOT_RELEASED"
+    missing = client.get(f"/api/v1/revisions/{rev_a['id']}/compare/nope", headers=admin_headers)
+    assert missing.status_code == 404
+
+
+def test_revision_compare_hides_out_of_scope_parts(client, admin_headers):
+    site = client.post(
+        "/api/v1/sites", headers=admin_headers, json={"code": "RL", "name": "Redline Site"}
+    ).json()
+    rev_a, rev_b = released_pair(client, admin_headers, project_id="PROJECT-A", site_id=site["id"])
+    scoped = {"X-User-ID": "site-user", "X-Roles": "designer", "X-Site-IDs": site["id"]}
+
+    response = client.get(f"/api/v1/revisions/{rev_a['id']}/compare/{rev_b['id']}", headers=scoped)
+
+    assert response.status_code == 404
+
+
+def test_baseline_compare_matches_and_skips_unrecorded_spec(client, admin_headers):
+    rev_a, rev_b = released_pair(client, admin_headers)
+    baselines = {
+        item["revision_id"]: item["id"]
+        for rev in (rev_a, rev_b)
+        for item in client.get(
+            f"/api/v1/revisions/{rev['id']}/bom-baselines", headers=admin_headers
+        ).json()
+    }
+    path = f"/api/v1/bom-baselines/{baselines[rev_a['id']]}/compare/{baselines[rev_b['id']]}"
+
+    recorded = client.get(path, headers=admin_headers).json()
+    assert by_find(recorded)["0010"]["changed_fields"] == [
+        "effective_from",
+        "reference_designators",
+    ]
+    assert recorded["counts"] == {"added": 1, "removed": 1, "modified": 1, "moved": 1}
+
+    with SessionLocal() as db:
+        baseline = db.get(BomBaseline, baselines[rev_a["id"]])
+        for line in db.scalars(
+            select(BomBaselineLine).where(BomBaselineLine.baseline_id == baseline.id)
+        ):
+            line.spec_recorded = False
+        db.commit()
+
+    legacy = client.get(path, headers=admin_headers).json()
+    # 기록되지 않은 옛 기준선과는 참조지정자·효력일을 비교하지 않아 0010은 변경 없음이다.
+    assert "0010" not in by_find(legacy)
+    assert by_find(legacy)["0025"]["change"] == "moved"
+
+
+def test_csv_export_escapes_spreadsheet_formulas(client, admin_headers):
+    rev_a, rev_b = released_pair(client, admin_headers, find_number_c3="=SUM(1)")
+
+    response = client.get(
+        f"/api/v1/revisions/{rev_a['id']}/compare/{rev_b['id']}/export.csv",
+        headers=admin_headers,
+    )
+
+    assert response.status_code == 200
+    assert response.headers["content-type"].startswith("text/csv")
+    body = response.text.lstrip("﻿")
+    assert body.splitlines()[0] == (
+        "find_number,previous_find_number,change,changed_fields,before,after"
+    )
+    assert "\n'=SUM(1),,removed," in body
+    assert "\n=SUM" not in body
+
+
+def test_redline_omits_children_outside_the_callers_scope(client, admin_headers):
+    site = client.post(
+        "/api/v1/sites", headers=admin_headers, json={"code": "RC", "name": "Child Scope Site"}
+    ).json()
+    # 상위 품목은 사업장 범위 안, 하위 품목은 사업장 미지정이라 범위 밖이다.
+    rev_a, rev_b = released_pair(client, admin_headers, site_id=site["id"])
+    scoped = {"X-User-ID": "site-user", "X-Roles": "designer", "X-Site-IDs": site["id"]}
+    path = f"/api/v1/revisions/{rev_a['id']}/compare/{rev_b['id']}"
+
+    admin_result = client.get(path, headers=admin_headers).json()
+    scoped_result = client.get(path, headers=scoped)
+    csv_result = client.get(path + "/export.csv", headers=scoped)
+
+    assert admin_result["counts"]["moved"] == 1
+    assert scoped_result.status_code == 200
+    assert scoped_result.json()["items"] == []
+    assert "RL-C" not in csv_result.text
diff --git a/apps/web/src/api.ts b/apps/web/src/api.ts
index b58acdb..b0b13d4 100644
--- a/apps/web/src/api.ts
+++ b/apps/web/src/api.ts
@@ -164,6 +164,19 @@ export function compareBomBaselines(baselineId: string, comparisonBaselineId: st
   return request(`/api/v1/bom-baselines/${baselineId}/compare/${comparisonBaselineId}`, { signal });
 }
 
+export function compareRevisions(revisionId: string, comparisonRevisionId: string, signal?: AbortSignal): Promise<BomRedline> {
+  return request(`/api/v1/revisions/${revisionId}/compare/${comparisonRevisionId}`, { signal });
+}
+
+export async function downloadRedlineCsv(redline: BomRedline): Promise<Blob> {
+  const path = redline.revision_id
+    ? `/api/v1/revisions/${redline.revision_id}/compare/${redline.comparison_revision_id}/export.csv`
+    : `/api/v1/bom-baselines/${redline.baseline_id}/compare/${redline.comparison_baseline_id}/export.csv`;
+  const response = await fetch(`${API_BASE_URL}${path}`, { headers: authHeaders() });
+  if (!response.ok) throw new Error('CSV export failed');
+  return response.blob();
+}
+
 export function getBomBaselines(revisionId: string, signal?: AbortSignal): Promise<BomBaseline[]> {
   return request(`/api/v1/revisions/${revisionId}/bom-baselines`, { signal });
 }
diff --git a/apps/web/src/components/RedlinePanel.test.tsx b/apps/web/src/components/RedlinePanel.test.tsx
new file mode 100644
index 0000000..539b6e7
--- /dev/null
+++ b/apps/web/src/components/RedlinePanel.test.tsx
@@ -0,0 +1,46 @@
+import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
+import { afterEach, describe, expect, it, vi } from 'vitest';
+import { RedlinePanel } from './RedlinePanel';
+import type { BomRedline } from '../types';
+
+afterEach(() => {
+  cleanup();
+  vi.restoreAllMocks();
+});
+
+const line = { child_revision_id: 'r1', part_number: 'RL-C1', revision: 'A', quantity: '1', unit: 'EA', alternate_group: null, alternate_priority: 0 };
+const redline: BomRedline = {
+  revision_id: 'rev-a',
+  comparison_revision_id: 'rev-b',
+  counts: { added: 0, removed: 0, modified: 1, moved: 1 },
+  items: [
+    { find_number: '0010', change: 'modified', changed_fields: ['reference_designators', 'effective_from'], before: { ...line, reference_designators: 'R1' }, after: { ...line, reference_designators: 'R1,R2', effective_from: '2026-01-01T00:00:00+00:00' } },
+    { find_number: '0025', previous_find_number: '0020', change: 'moved', changed_fields: ['find_number'], before: line, after: line },
+  ],
+};
+
+describe('RedlinePanel', () => {
+  it('shows spec changes and a moved find number, and filters by change type', () => {
+    render(<RedlinePanel redline={redline} title="리비전 변경" />);
+
+    expect(screen.getByText('참조지정자, 효력 시작')).toBeTruthy();
+    expect(screen.getByText('0020 → 0025')).toBeTruthy();
+    expect(screen.getByText('R1 · —~— → R1,R2 · 2026-01-01~—')).toBeTruthy();
+
+    fireEvent.click(screen.getByRole('button', { name: '재배번 1' }));
+    expect(screen.queryByText('참조지정자, 효력 시작')).toBeNull();
+    expect(screen.getByText('0020 → 0025')).toBeTruthy();
+  });
+
+  it('exports the revision comparison as CSV through the authorized endpoint', async () => {
+    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('find_number', { status: 200 }));
+    Object.assign(URL, { createObjectURL: vi.fn(() => 'blob:x'), revokeObjectURL: vi.fn() });
+    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
+
+    render(<RedlinePanel redline={redline} />);
+    fireEvent.click(screen.getByRole('button', { name: 'CSV 내보내기' }));
+
+    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
+    expect(String(fetchMock.mock.calls[0][0])).toBe('/api/v1/revisions/rev-a/compare/rev-b/export.csv');
+  });
+});
diff --git a/apps/web/src/components/RedlinePanel.tsx b/apps/web/src/components/RedlinePanel.tsx
new file mode 100644
index 0000000..2bd2f58
--- /dev/null
+++ b/apps/web/src/components/RedlinePanel.tsx
@@ -0,0 +1,62 @@
+import { useState } from 'react';
+import { downloadRedlineCsv } from '../api';
+import type { BomRedline } from '../types';
+import { ErrorNotice } from './ErrorNotice';
+
+type Filter = 'all' | 'added' | 'removed' | 'modified' | 'moved';
+
+const changeLabel = { added: '추가', removed: '삭제', modified: '수정', moved: '재배번' } as const;
+const fieldLabel: Record<string, string> = {
+  child_revision_id: '품목',
+  quantity: '수량',
+  unit: '단위',
+  alternate_group: '대체 그룹',
+  alternate_priority: '대체 우선순위',
+  reference_designators: '참조지정자',
+  effective_from: '효력 시작',
+  effective_to: '효력 종료',
+  find_number: 'Find Number',
+};
+
+type Side = NonNullable<BomRedline['items'][number]['before']>;
+
+function describe(side: Side | null): string {
+  return side ? `${side.part_number} Rev ${side.revision} · ${side.quantity} ${side.unit}` : '—';
+}
+
+export function RedlinePanel({ redline, title = '기준선 변경' }: { redline: BomRedline; title?: string }) {
+  const [filter, setFilter] = useState<Filter>('all');
+  const [exportError, setExportError] = useState<string | null>(null);
+  const visible = redline.items.filter((item) => filter === 'all' || item.change === filter);
+  const exportCsv = async () => {
+    setExportError(null);
+    try {
+      const url = URL.createObjectURL(await downloadRedlineCsv(redline));
+      const link = document.createElement('a');
+      link.href = url;
+      link.download = 'bom-redline.csv';
+      link.click();
+      URL.revokeObjectURL(url);
+    } catch {
+      setExportError('Redline CSV를 내보내지 못했습니다.');
+    }
+  };
+  const pick = (name: Filter, label: string, count: number) => <button type="button" aria-pressed={filter === name} onClick={() => setFilter(name)}>{label} {count}</button>;
+  return <section className="panel redline-panel">
+    <div className="panel__heading"><div><p className="eyebrow">BOM REDLINE</p><h2>{title}</h2></div><button type="button" className="button button--quiet" onClick={() => void exportCsv()}>CSV 내보내기</button></div>
+    {exportError && <ErrorNotice message={exportError} />}
+    <div className="redline-counts">{pick('all', '전체', redline.items.length)}{pick('added', '추가', redline.counts.added)}{pick('removed', '삭제', redline.counts.removed)}{pick('modified', '수정', redline.counts.modified)}{pick('moved', '재배번', redline.counts.moved ?? 0)}</div>
+    <div className="table-wrap"><table><thead><tr><th>Find</th><th>변경</th><th>변경 속성</th><th>이전 구성</th><th>현재 구성</th><th>대체품</th><th>참조지정자·효력</th></tr></thead><tbody>
+      {visible.length === 0 && <tr><td colSpan={7} className="table-state">{redline.items.length === 0 ? '기준선 간 변경이 없습니다.' : '선택한 변경 유형이 없습니다.'}</td></tr>}
+      {visible.map((item) => <tr key={`${item.previous_find_number ?? ''}>${item.find_number}`} className={`redline-row redline-row--${item.change}`}>
+        <td>{item.previous_find_number ? `${item.previous_find_number} → ${item.find_number}` : item.find_number}</td>
+        <td>{changeLabel[item.change]}</td>
+        <td>{item.changed_fields.map((field) => fieldLabel[field] ?? field).join(', ')}</td>
+        <td>{describe(item.before)}</td>
+        <td>{describe(item.after)}</td>
+        <td>{item.before?.alternate_group ?? '—'}{item.before?.alternate_priority ? ` (${item.before.alternate_priority})` : ''}{item.before && item.after && (item.before.alternate_group !== item.after.alternate_group || item.before.alternate_priority !== item.after.alternate_priority) ? ` → ${item.after.alternate_group ?? '—'}${item.after.alternate_priority ? ` (${item.after.alternate_priority})` : ''}` : ''}</td>
+        <td>{[item.before, item.after].map((side) => side && (side.reference_designators || side.effective_from || side.effective_to) ? `${side.reference_designators ?? '—'} · ${side.effective_from?.slice(0, 10) ?? '—'}~${side.effective_to?.slice(0, 10) ?? '—'}` : '—').join(' → ')}</td>
+      </tr>)}
+    </tbody></table></div>
+  </section>;
+}
diff --git a/apps/web/src/pages/ChangeWorkspace.tsx b/apps/web/src/pages/ChangeWorkspace.tsx
index a108b25..8af2963 100644
--- a/apps/web/src/pages/ChangeWorkspace.tsx
+++ b/apps/web/src/pages/ChangeWorkspace.tsx
@@ -1,8 +1,9 @@
 import { useEffect, useState } from 'react';
-import { getChange, getChangeImpact } from '../api';
+import { compareRevisions, getChange, getChangeImpact, getPartRevisions } from '../api';
 import { ErrorNotice } from '../components/ErrorNotice';
+import { RedlinePanel } from '../components/RedlinePanel';
 import { StatusBadge } from '../components/StatusBadge';
-import type { Change, ChangeImpact } from '../types';
+import type { BomRedline, Change, ChangeImpact } from '../types';
 import { stateTone } from '../ui';
 
 const relationLabel: Record<string, string> = {
@@ -15,6 +16,8 @@ export function ChangeWorkspace({ changeId, navigate }: { changeId: string; navi
   const [change, setChange] = useState<Change | null>(null);
   const [impact, setImpact] = useState<ChangeImpact | null>(null);
   const [error, setError] = useState<string | null>(null);
+  const [redline, setRedline] = useState<BomRedline | null>(null);
+  const [redlineError, setRedlineError] = useState<string | null>(null);
   useEffect(() => {
     const controller = new AbortController();
     Promise.all([getChange(changeId, controller.signal), getChangeImpact(changeId, controller.signal)])
@@ -24,6 +27,21 @@ export function ChangeWorkspace({ changeId, navigate }: { changeId: string; navi
       });
     return () => controller.abort();
   }, [changeId]);
+  const openRedline = async (partId: string, revisionId: string) => {
+    setRedlineError(null);
+    try {
+      const revisions = await getPartRevisions(partId);
+      const target = revisions.find((item) => item.id === revisionId);
+      const previous = revisions
+        .filter((item) => item.id !== revisionId && (item.state === 'Released' || item.state === 'Superseded') && (!target || item.created_at < target.created_at))
+        .sort((a, b) => b.created_at.localeCompare(a.created_at))[0];
+      if (!previous) { setRedline(null); setRedlineError('비교할 이전 릴리스 리비전이 없습니다.'); return; }
+      setRedline(await compareRevisions(previous.id, revisionId));
+    } catch {
+      setRedline(null);
+      setRedlineError('Redline을 불러오지 못했습니다. 변경 대상 리비전이 릴리스된 뒤 비교할 수 있습니다.');
+    }
+  };
   if (error) return <ErrorNotice message={error} />;
   if (!change || !impact) return <div className="panel table-state">변경 작업공간을 준비하는 중입니다.</div>;
   return <>
@@ -31,6 +49,8 @@ export function ChangeWorkspace({ changeId, navigate }: { changeId: string; navi
     <div className="object-header"><div><p className="eyebrow">{change.change_type} WORKSPACE</p><h1>{change.change_number}</h1><p>{change.title}</p></div><StatusBadge label={change.state} tone={stateTone(change.state)} /></div>
     <div className="impact-metrics"><div><span>직접 영향</span><strong>{impact.counts.affected ?? 0}</strong></div><div><span>상위 사용처</span><strong>{impact.counts.upstream ?? 0}</strong></div><div><span>하위 구성품</span><strong>{impact.counts.downstream ?? 0}</strong></div></div>
     {impact.warnings.map((warning) => <ErrorNotice key={warning} message={warning} />)}
-    <div className="content-grid"><section className="panel"><div className="panel__heading"><div><p className="eyebrow">IMPACT ANALYSIS</p><h2>영향 품목</h2></div></div><div className="table-wrap"><table><thead><tr><th>관계</th><th>품목번호</th><th>리비전</th><th>깊이</th></tr></thead><tbody>{impact.items.map((item) => <tr key={`${item.relation}-${item.revision_id}-${item.source_revision_id}`}><td>{relationLabel[item.relation] ?? item.relation}</td><td><button className="table-link" onClick={() => navigate(`/products/${item.part_id}`)}>{item.part_number}</button></td><td>{item.revision}</td><td>{item.depth}</td></tr>)}</tbody></table></div></section><aside className="panel details-panel"><p className="eyebrow">CHANGE DETAILS</p><h2>{change.change_number}</h2><dl><dt>유형</dt><dd>{change.change_type}</dd><dt>상태</dt><dd>{change.state}</dd><dt>작성자</dt><dd>{change.updated_by}</dd><dt>버전</dt><dd>{change.version}</dd></dl><hr /><h3>변경 사유</h3><p>{change.reason}</p></aside></div>
+    <div className="content-grid"><section className="panel"><div className="panel__heading"><div><p className="eyebrow">IMPACT ANALYSIS</p><h2>영향 품목</h2></div></div><div className="table-wrap"><table><thead><tr><th>관계</th><th>품목번호</th><th>리비전</th><th>깊이</th><th>Redline</th></tr></thead><tbody>{impact.items.map((item) => <tr key={`${item.relation}-${item.revision_id}-${item.source_revision_id}`}><td>{relationLabel[item.relation] ?? item.relation}</td><td><button className="table-link" onClick={() => navigate(`/products/${item.part_id}`)}>{item.part_number}</button></td><td>{item.revision}</td><td>{item.depth}</td><td>{item.relation === 'affected' ? <button className="table-link" onClick={() => void openRedline(item.part_id, item.revision_id)}>Redline 열기</button> : '—'}</td></tr>)}</tbody></table></div></section><aside className="panel details-panel"><p className="eyebrow">CHANGE DETAILS</p><h2>{change.change_number}</h2><dl><dt>유형</dt><dd>{change.change_type}</dd><dt>상태</dt><dd>{change.state}</dd><dt>작성자</dt><dd>{change.updated_by}</dd><dt>버전</dt><dd>{change.version}</dd></dl><hr /><h3>변경 사유</h3><p>{change.reason}</p></aside></div>
+    {redlineError && <ErrorNotice message={redlineError} />}
+    {redline && <RedlinePanel redline={redline} title="리비전 변경" />}
   </>;
 }
diff --git a/apps/web/src/pages/PartWorkspace.tsx b/apps/web/src/pages/PartWorkspace.tsx
index 7849080..a44639e 100644
--- a/apps/web/src/pages/PartWorkspace.tsx
+++ b/apps/web/src/pages/PartWorkspace.tsx
@@ -1,7 +1,8 @@
 import { Fragment, useEffect, useMemo, useState, type UIEvent } from 'react';
-import { compareBomBaselines, getBomBaselines, getBomExplosion, getDigitalThread, getPart, getPartRevisions, getWhereUsed } from '../api';
+import { compareBomBaselines, compareRevisions, getBomBaselines, getBomExplosion, getDigitalThread, getPart, getPartRevisions, getWhereUsed } from '../api';
 import { ErrorNotice } from '../components/ErrorNotice';
 import { DocumentFileList } from '../components/DocumentFileList';
+import { RedlinePanel } from '../components/RedlinePanel';
 import { StatusBadge } from '../components/StatusBadge';
 import type { BomBaseline, BomNode, BomRedline, DigitalThread, Part, Revision } from '../types';
 import { stateTone } from '../ui';
@@ -37,7 +38,7 @@ export function PartWorkspace({ partId, navigate }: { partId: string; navigate:
   const [redline, setRedline] = useState<BomRedline | null>(null);
   const [compareError, setCompareError] = useState<string | null>(null);
   const [comparing, setComparing] = useState(false);
-  const [redlineFilter, setRedlineFilter] = useState<'all' | 'added' | 'removed' | 'modified'>('all');
+  const [compareRevisionId, setCompareRevisionId] = useState('');
   const [selectedNode, setSelectedNode] = useState<BomNode | null>(null);
   const [error, setError] = useState<string | null>(null);
   useEffect(() => {
@@ -85,7 +86,6 @@ export function PartWorkspace({ partId, navigate }: { partId: string; navigate:
     setComparing(true);
     try {
       setRedline(await compareBomBaselines(source.id, target.id));
-      setRedlineFilter('all');
     } catch {
       setCompareError('기준선 비교를 불러오지 못했습니다.');
       setRedline(null);
@@ -93,7 +93,23 @@ export function PartWorkspace({ partId, navigate }: { partId: string; navigate:
       setComparing(false);
     }
   };
-  const visibleRedline = redline?.items.filter((item) => redlineFilter === 'all' || item.change === redlineFilter) ?? [];
+  const releasedOthers = revisions.filter((item) => item.id !== revisionId && (item.state === 'Released' || item.state === 'Superseded'));
+  const loadRevisionRedline = async () => {
+    const target = compareRevisionId || releasedOthers[0]?.id;
+    if (!target || !revision || (revision.state !== 'Released' && revision.state !== 'Superseded')) { setCompareError('릴리스된 리비전 두 개가 있어야 직접 비교할 수 있습니다.'); return; }
+    setCompareError(null);
+    setComparing(true);
+    try {
+      const other = revisions.find((item) => item.id === target);
+      const [older, newer] = other && other.created_at > revision.created_at ? [revision.id, target] : [target, revision.id];
+      setRedline(await compareRevisions(older, newer));
+    } catch {
+      setCompareError('리비전 비교를 불러오지 못했습니다.');
+      setRedline(null);
+    } finally {
+      setComparing(false);
+    }
+  };
   const tabs = [['details', '기본정보'], ['bom', 'EBOM'], ['where-used', 'Where-used'], ['documents', '문서'], ['changes', '변경'], ['audit', '감사']];
-  return <><button className="breadcrumb" type="button" onClick={() => navigate('/products')}>제품 / 품목 검색</button><div className="object-header"><div><p className="eyebrow">PART WORKSPACE</p><h1>{part.part_number} <span>/ Rev {revision?.revision ?? '-'}</span></h1><p>{part.name}</p></div><div className="object-actions"><button className="button button--quiet" disabled={baselines.length < 2} onClick={() => void loadRedline()}>기준선 비교</button><button className="button button--quiet">ECR 생성</button><button className="button button--primary">검토 제출</button></div></div><div className="configuration-bar"><label>리비전 <select value={revisionId} onChange={(event) => setRevisionId(event.target.value)}>{revisions.map((item) => <option key={item.id} value={item.id}>{item.revision} · {item.state}</option>)}</select></label><span>구성 규칙: 최신 작업/릴리스</span><span>효력일: 현재</span><span>사업장: {part.site_id ?? '미지정'}</span>{revision && <StatusBadge label={revision.state} tone={stateTone(revision.state)} />}</div>{baselines.length > 1 && <div className="redline-toolbar"><label>비교 기준선 <select value={compareBaselineId} onChange={(event) => setCompareBaselineId(event.target.value)}>{baselines.slice().sort((a,b) => a.created_at.localeCompare(b.created_at)).slice(0,-1).map((baseline) => <option key={baseline.id} value={baseline.id}>{new Date(baseline.created_at).toLocaleString('ko-KR')} · {baseline.checksum.slice(0,8)}</option>)}</select></label><span>최신 기준선과 선택 기준선을 비교합니다.</span><button className="button button--primary" disabled={comparing} onClick={() => void loadRedline()}>{comparing ? "비교 중…" : "비교 실행"}</button></div>}{compareError && <ErrorNotice message={compareError} />}{redline && <section className="panel redline-panel"><div className="panel__heading"><div><p className="eyebrow">BOM REDLINE</p><h2>기준선 변경</h2></div></div><div className="redline-counts"><button type="button" aria-pressed={redlineFilter === "all"} onClick={() => setRedlineFilter("all")}>전체 {redline.items.length}</button><button type="button" aria-pressed={redlineFilter === "added"} onClick={() => setRedlineFilter("added")}>추가 {redline.counts.added}</button><button type="button" aria-pressed={redlineFilter === "removed"} onClick={() => setRedlineFilter("removed")}>삭제 {redline.counts.removed}</button><button type="button" aria-pressed={redlineFilter === "modified"} onClick={() => setRedlineFilter("modified")}>수정 {redline.counts.modified}</button></div><div className="table-wrap"><table><thead><tr><th>Find</th><th>변경</th><th>변경 속성</th><th>이전 구성</th><th>현재 구성</th><th>대체품</th></tr></thead><tbody>{visibleRedline.length === 0 && <tr><td colSpan={6} className="table-state">{redline.items.length === 0 ? "기준선 간 변경이 없습니다." : "선택한 변경 유형이 없습니다."}</td></tr>}{visibleRedline.map((item) => <tr key={item.find_number} className={`redline-row redline-row--${item.change}`}><td>{item.find_number}</td><td>{item.change === 'added' ? '추가' : item.change === 'removed' ? '삭제' : '수정'}</td><td>{item.changed_fields.map((field) => field === 'child_revision_id' ? '품목' : field === 'quantity' ? '수량' : field === 'unit' ? '단위' : field === 'alternate_group' ? '대체 그룹' : field === 'alternate_priority' ? '대체 우선순위' : field).join(', ')}</td><td>{item.before ? `${item.before.part_number} Rev ${item.before.revision} · ${item.before.quantity} ${item.before.unit}` : '—'}</td><td>{item.after ? `${item.after.part_number} Rev ${item.after.revision} · ${item.after.quantity} ${item.after.unit}` : '—'}</td><td>{item.before?.alternate_group ?? '—'}{item.before?.alternate_priority ? ` (${item.before.alternate_priority})` : ''}{item.before && item.after && (item.before.alternate_group !== item.after.alternate_group || item.before.alternate_priority !== item.after.alternate_priority) ? ` → ${item.after.alternate_group ?? '—'}${item.after.alternate_priority ? ` (${item.after.alternate_priority})` : ''}` : ''}</td></tr>)}</tbody></table></div></section>}<div className="workspace-tabs" role="tablist">{tabs.map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div><div className="work-mode-layout"><section className="panel structure-workspace"><div className="structure-toolbar"><strong>{tab === 'where-used' ? '상위 사용처' : tab === 'bom' ? '제품 구조' : tabs.find(([id]) => id === tab)?.[1]}</strong><div><button className="button button--quiet">열 설정</button><button className="button button--quiet">필터</button></div></div>{tab === 'bom' && <BomTable nodes={bom} onSelect={setSelectedNode} />}{tab === 'where-used' && <BomTable nodes={whereUsed} onSelect={setSelectedNode} />}{tab === 'details' && <dl className="property-grid"><dt>품목번호</dt><dd>{part.part_number}</dd><dt>품명</dt><dd>{part.name}</dd><dt>분류</dt><dd>{part.classification}</dd><dt>프로젝트</dt><dd>{part.project_id ?? '공통'}</dd><dt>설명</dt><dd>{revision?.description ?? '설명 없음'}</dd></dl>}{tab === 'documents' && <div className="table-wrap"><table><thead><tr><th>관계</th><th>문서번호</th><th>Rev</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.documents.length === 0 && <tr><td colSpan={5} className="table-state">연결된 문서가 없습니다.</td></tr>}{digitalThread?.documents.map((document) => <Fragment key={document.relation_id}><tr key={`${document.relation_id}-document`}><td>{document.relation_type}</td><td><strong>{document.document_number}</strong></td><td>{document.revision}</td><td>{document.title}</td><td><StatusBadge label={document.state} tone={stateTone(document.state)} /></td></tr><tr key={`${document.relation_id}-files`}><td colSpan={5} className="document-files-cell"><DocumentFileList revisionId={document.document_revision_id} /></td></tr></Fragment>)}</tbody></table></div>}{tab === 'changes' && <div className="table-wrap"><table><thead><tr><th>변경번호</th><th>유형</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.changes.length === 0 && <tr><td colSpan={4} className="table-state">관련 변경이 없습니다.</td></tr>}{digitalThread?.changes.map((change) => <tr key={change.id}><td><button className="table-link" onClick={() => navigate(`/changes/${change.id}`)}>{change.change_number}</button></td><td>{change.change_type}</td><td>{change.title}</td><td><StatusBadge label={change.state} tone={stateTone(change.state)} /></td></tr>)}</tbody></table></div>}{tab === 'audit' && <div className="table-wrap"><table><thead><tr><th>일시</th><th>작업</th><th>사용자</th><th>사유</th></tr></thead><tbody>{digitalThread?.audit_events.length === 0 && <tr><td colSpan={4} className="table-state">표시 가능한 감사 이벤트가 없습니다.</td></tr>}{digitalThread?.audit_events.map((event) => <tr key={event.id}><td>{new Date(event.created_at).toLocaleString('ko-KR')}</td><td>{event.action}</td><td>{event.actor}</td><td>{event.reason ?? '-'}</td></tr>)}</tbody></table></div>}</section><aside className="panel details-panel"><p className="eyebrow">DETAILS MODE</p><h2>{selectedNode?.part_number ?? part.part_number}</h2>{selectedNode ? <dl><dt>리비전</dt><dd>{selectedNode.revision}</dd><dt>수량</dt><dd>{formatQuantity(selectedNode.cumulative_quantity)} {selectedNode.unit}</dd><dt>경로 깊이</dt><dd>{selectedNode.depth}</dd><dt>상태</dt><dd>{selectedNode.state}</dd></dl> : <p>구조의 행을 선택하면 속성과 관계를 한 화면에서 확인할 수 있습니다.</p>}<hr /><h3>Digital Thread</h3><ul className="relation-list"><li>관련 문서 <strong>{digitalThread?.documents.length ?? 0}</strong></li><li>관련 변경 <strong>{digitalThread?.changes.length ?? 0}</strong></li><li>감사 이벤트 <strong>{digitalThread?.audit_events.length ?? 0}</strong></li></ul></aside></div></>;
+  return <><button className="breadcrumb" type="button" onClick={() => navigate('/products')}>제품 / 품목 검색</button><div className="object-header"><div><p className="eyebrow">PART WORKSPACE</p><h1>{part.part_number} <span>/ Rev {revision?.revision ?? '-'}</span></h1><p>{part.name}</p></div><div className="object-actions"><button className="button button--quiet" disabled={baselines.length < 2} onClick={() => void loadRedline()}>기준선 비교</button><button className="button button--quiet" disabled={comparing || releasedOthers.length === 0 || !revision || (revision.state !== 'Released' && revision.state !== 'Superseded')} onClick={() => void loadRevisionRedline()}>리비전 비교</button><button className="button button--quiet">ECR 생성</button><button className="button button--primary">검토 제출</button></div></div><div className="configuration-bar"><label>리비전 <select value={revisionId} onChange={(event) => setRevisionId(event.target.value)}>{revisions.map((item) => <option key={item.id} value={item.id}>{item.revision} · {item.state}</option>)}</select></label><span>구성 규칙: 최신 작업/릴리스</span><span>효력일: 현재</span><span>사업장: {part.site_id ?? '미지정'}</span>{revision && <StatusBadge label={revision.state} tone={stateTone(revision.state)} />}{releasedOthers.length > 0 && <label>비교 리비전 <select value={compareRevisionId} onChange={(event) => setCompareRevisionId(event.target.value)}>{releasedOthers.map((item) => <option key={item.id} value={item.id}>{item.revision} · {item.state}</option>)}</select></label>}</div>{baselines.length > 1 && <div className="redline-toolbar"><label>비교 기준선 <select value={compareBaselineId} onChange={(event) => setCompareBaselineId(event.target.value)}>{baselines.slice().sort((a,b) => a.created_at.localeCompare(b.created_at)).slice(0,-1).map((baseline) => <option key={baseline.id} value={baseline.id}>{new Date(baseline.created_at).toLocaleString('ko-KR')} · {baseline.checksum.slice(0,8)}</option>)}</select></label><span>최신 기준선과 선택 기준선을 비교합니다.</span><button className="button button--primary" disabled={comparing} onClick={() => void loadRedline()}>{comparing ? "비교 중…" : "비교 실행"}</button></div>}{compareError && <ErrorNotice message={compareError} />}{redline && <RedlinePanel redline={redline} title={redline.revision_id ? '리비전 변경' : '기준선 변경'} />}<div className="workspace-tabs" role="tablist">{tabs.map(([id, label]) => <button key={id} role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div><div className="work-mode-layout"><section className="panel structure-workspace"><div className="structure-toolbar"><strong>{tab === 'where-used' ? '상위 사용처' : tab === 'bom' ? '제품 구조' : tabs.find(([id]) => id === tab)?.[1]}</strong><div><button className="button button--quiet">열 설정</button><button className="button button--quiet">필터</button></div></div>{tab === 'bom' && <BomTable nodes={bom} onSelect={setSelectedNode} />}{tab === 'where-used' && <BomTable nodes={whereUsed} onSelect={setSelectedNode} />}{tab === 'details' && <dl className="property-grid"><dt>품목번호</dt><dd>{part.part_number}</dd><dt>품명</dt><dd>{part.name}</dd><dt>분류</dt><dd>{part.classification}</dd><dt>프로젝트</dt><dd>{part.project_id ?? '공통'}</dd><dt>설명</dt><dd>{revision?.description ?? '설명 없음'}</dd></dl>}{tab === 'documents' && <div className="table-wrap"><table><thead><tr><th>관계</th><th>문서번호</th><th>Rev</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.documents.length === 0 && <tr><td colSpan={5} className="table-state">연결된 문서가 없습니다.</td></tr>}{digitalThread?.documents.map((document) => <Fragment key={document.relation_id}><tr key={`${document.relation_id}-document`}><td>{document.relation_type}</td><td><strong>{document.document_number}</strong></td><td>{document.revision}</td><td>{document.title}</td><td><StatusBadge label={document.state} tone={stateTone(document.state)} /></td></tr><tr key={`${document.relation_id}-files`}><td colSpan={5} className="document-files-cell"><DocumentFileList revisionId={document.document_revision_id} /></td></tr></Fragment>)}</tbody></table></div>}{tab === 'changes' && <div className="table-wrap"><table><thead><tr><th>변경번호</th><th>유형</th><th>제목</th><th>상태</th></tr></thead><tbody>{digitalThread?.changes.length === 0 && <tr><td colSpan={4} className="table-state">관련 변경이 없습니다.</td></tr>}{digitalThread?.changes.map((change) => <tr key={change.id}><td><button className="table-link" onClick={() => navigate(`/changes/${change.id}`)}>{change.change_number}</button></td><td>{change.change_type}</td><td>{change.title}</td><td><StatusBadge label={change.state} tone={stateTone(change.state)} /></td></tr>)}</tbody></table></div>}{tab === 'audit' && <div className="table-wrap"><table><thead><tr><th>일시</th><th>작업</th><th>사용자</th><th>사유</th></tr></thead><tbody>{digitalThread?.audit_events.length === 0 && <tr><td colSpan={4} className="table-state">표시 가능한 감사 이벤트가 없습니다.</td></tr>}{digitalThread?.audit_events.map((event) => <tr key={event.id}><td>{new Date(event.created_at).toLocaleString('ko-KR')}</td><td>{event.action}</td><td>{event.actor}</td><td>{event.reason ?? '-'}</td></tr>)}</tbody></table></div>}</section><aside className="panel details-panel"><p className="eyebrow">DETAILS MODE</p><h2>{selectedNode?.part_number ?? part.part_number}</h2>{selectedNode ? <dl><dt>리비전</dt><dd>{selectedNode.revision}</dd><dt>수량</dt><dd>{formatQuantity(selectedNode.cumulative_quantity)} {selectedNode.unit}</dd><dt>경로 깊이</dt><dd>{selectedNode.depth}</dd><dt>상태</dt><dd>{selectedNode.state}</dd></dl> : <p>구조의 행을 선택하면 속성과 관계를 한 화면에서 확인할 수 있습니다.</p>}<hr /><h3>Digital Thread</h3><ul className="relation-list"><li>관련 문서 <strong>{digitalThread?.documents.length ?? 0}</strong></li><li>관련 변경 <strong>{digitalThread?.changes.length ?? 0}</strong></li><li>감사 이벤트 <strong>{digitalThread?.audit_events.length ?? 0}</strong></li></ul></aside></div></>;
 }
diff --git a/apps/web/src/types.ts b/apps/web/src/types.ts
index 39b938e..4d34b15 100644
--- a/apps/web/src/types.ts
+++ b/apps/web/src/types.ts
@@ -187,19 +187,35 @@ export interface SearchFilters {
   classification?: string;
 }
 
+export interface BomRedlineLine {
+  child_revision_id: string;
+  part_number: string;
+  revision: string;
+  quantity: string;
+  unit: string;
+  alternate_group: string | null;
+  alternate_priority: number;
+  reference_designators?: string | null;
+  effective_from?: string | null;
+  effective_to?: string | null;
+}
+
 export interface BomRedlineItem {
   find_number: string;
-  change: 'added' | 'removed' | 'modified';
+  previous_find_number?: string | null;
+  change: 'added' | 'removed' | 'modified' | 'moved';
   changed_fields: string[];
-  before: { child_revision_id: string; part_number: string; revision: string; quantity: string; unit: string; alternate_group: string | null; alternate_priority: number } | null;
-  after: { child_revision_id: string; part_number: string; revision: string; quantity: string; unit: string; alternate_group: string | null; alternate_priority: number } | null;
+  before: BomRedlineLine | null;
+  after: BomRedlineLine | null;
 }
 
 export interface BomRedline {
-  baseline_id: string;
-  comparison_baseline_id: string;
+  baseline_id?: string | null;
+  comparison_baseline_id?: string | null;
+  revision_id?: string | null;
+  comparison_revision_id?: string | null;
   items: BomRedlineItem[];
-  counts: Record<'added' | 'removed' | 'modified', number>;
+  counts: Record<'added' | 'removed' | 'modified', number> & { moved?: number };
 }
 
 export interface BomBaseline {
diff --git a/domains/core/checklist.md b/domains/core/checklist.md
index b44e75a..1048995 100644
--- a/domains/core/checklist.md
+++ b/domains/core/checklist.md
@@ -141,3 +141,12 @@
 - [x] R1–R8과 현행 PLM 필드·BOM·분류 계약 대조.
 - [x] R5 구현 이벤트와 중앙 Event Schema·ADR 표기의 불일치 확인 및 Claude 후속 전달.
 - [x] PLM API·스키마 변경 없이 DEC-QP-002 검토 승인 및 context-notes 기록.
+
+## 2026-12-08 B-08 Redline 변경 사양 확장
+
+- [x] grill-me로 범위 확정: 효력일·참조지정자 비교, Find Number 재배번(moved), 릴리스 리비전 직접 비교, ECO 상세 진입, CSV 내보내기. XLSX·다단계 비교는 제외.
+- [x] `0011_baseline_line_spec.sql`: `bom_baseline_lines`에 참조지정자·효력 시작/종료·`spec_recorded` 추가. 옛 기준선은 `spec_recorded=false`라 해당 필드를 비교하지 않음.
+- [x] API: 기준선·리비전 비교와 CSV 4개 라우트. 기존 응답 필드 유지, `moved` 및 `previous_find_number` 추가. 초안 리비전은 409 `REVISION_NOT_RELEASED`.
+- [x] 보안 검토 반영: 범위 밖 하위 품목은 비교·CSV에서 제외(`filter_bom_scope`와 동일 정책), CSV 수식 주입 방어.
+- [x] 시험: API 37개(신규 6), Web 9개(신규 2), Chrome E2E 38개(신규 11). Ruff(변경 파일)·TypeScript·빌드 통과.
+- [ ] 독립 reviewer 검토 결과 반영.
diff --git a/domains/core/context-notes.md b/domains/core/context-notes.md
index e760198..b9cfe0f 100644
--- a/domains/core/context-notes.md
+++ b/domains/core/context-notes.md
@@ -344,3 +344,13 @@ CTF 지원팀(Codex)의 PLM G0 개발계획을 검토·승인했다. ADR·소유
 - R1–R8의 사용자 승인 결론은 현행 PLM API와 일치하며, PLM API·스키마 확장 없이 B-04를 닫는 데 동의했다. R1 project 제한은 B-06/R9와 일치한다.
 - R5는 현재 PLM 코드/AsyncAPI의 `com.axplm.product.released.v1`를 유지한다. 중앙 event-schema 및 ADR-017·DEC-QP-001에는 `com.ax.plm.revision.released.v1`가 남아 있어 서로 다르다.
 - DEC-QP-002와 B-07 기록에 따라 O2 전 Claude/Platform이 중앙 정본·기존 결정 문서를 정합해야 한다. PLM 코드는 바꾸지 않는다. 상세: `../../../collab/qms-plm/decisions/DEC-QP-002-master-data-phase2.md`.
+
+## 2026-12-08 B-08 Redline 변경 사양 확장
+
+- 비교 키는 Find Number다. 같은 하위 리비전이 사라진 번호에서 새 번호로 옮겨 가면 삭제+추가 대신 `moved`로 합치고 `previous_find_number`를 채운다. 응답의 기존 필드와 의미는 유지했고 `counts`에 `moved`만 추가했다.
+- 기준선 라인에 참조지정자·효력일이 없어 `0011` 마이그레이션으로 컬럼을 추가했다. 브리프 외에 `spec_recorded`를 더했다. 이전 기준선과 새 기준선을 비교할 때 값이 null이라는 이유만으로 "변경"이 나오지 않게 하려는 것이다. 기록된 쪽끼리만 해당 필드를 비교한다. 기준선 체크섬 계산 입력은 바꾸지 않았다.
+- 리비전 직접 비교는 `Released`·`Superseded` 리비전의 현재 `bom_lines`를 쓴다. 상위 두 품목은 `enforce_part_scope`, 하위 품목은 범위 밖이면 라인을 제외한다. 보안 검토에서 하위 품목 노출이 지적되어 수정했다.
+- 보안 검토의 낮음 항목은 반영하지 않았다. 부재와 범위 밖 404의 `code`가 `REVISION_NOT_FOUND`/`PART_NOT_FOUND`로 다르다. 이 파일 전반의 기존 패턴이라 일괄 정책으로 다뤄야 한다.
+- CSV는 `=`, `+`, `-`, `@`, 탭, CR로 시작하는 셀 앞에 `'`를 붙인다. UTF-8 BOM을 포함한다. XLSX 내보내기는 후속이다.
+- UI는 `RedlinePanel` 컴포넌트로 추출해 품목 작업공간과 변경 상세가 공유한다. 변경 상세의 "Redline 열기"는 대상 리비전과 그보다 앞선 릴리스 리비전을 비교한다.
+- 푸시는 사용자 결정으로 보류 중이다. 필요 시 `PLM-08.md`로 정리해 GitHub 백업과 B-PC 전달을 한다.
diff --git a/scripts/e2e-browser.mjs b/scripts/e2e-browser.mjs
index eeda10a..c82807d 100644
--- a/scripts/e2e-browser.mjs
+++ b/scripts/e2e-browser.mjs
@@ -72,10 +72,10 @@ async function waitUntil(label, predicate, timeoutMs = 30000) {
   throw new Error(`${label} timed out${lastError ? `: ${lastError.message}` : ''}`);
 }
 
-async function jsonRequest(base, route, method = 'GET', body) {
+async function jsonRequest(base, route, method = 'GET', body, extraHeaders = {}) {
   const response = await fetch(`${base}${route}`, {
     method,
-    headers: { 'X-User-ID': 'browser-e2e', 'X-Roles': 'admin', 'Content-Type': 'application/json' },
+    headers: { 'X-User-ID': 'browser-e2e', 'X-Roles': 'admin', 'Content-Type': 'application/json', ...extraHeaders },
     body: body === undefined ? undefined : JSON.stringify(body),
   });
   const payload = await response.json();
@@ -281,6 +281,35 @@ async function main() {
     reason: '브라우저 E2E 영향 검증', affected_revision_ids: [child.revision.id],
   });
 
+  // Redline 시나리오: 릴리스된 두 리비전(참조지정자 변경·Find Number 재배번)을 업무 API로 만든다.
+  async function releaseRevision(revision, number) {
+    await jsonRequest(apiBase, `/api/v1/revisions/${revision.id}/transitions`, 'POST', { target_state: 'Review', reason: 'e2e review' }, { 'If-Match': '"1"' });
+    const eco = await jsonRequest(apiBase, '/api/v1/changes', 'POST', {
+      change_number: number, change_type: 'ECO', title: `${number} 릴리스`, reason: 'Redline E2E', affected_revision_ids: [revision.id],
+    });
+    let version = 1;
+    for (const state of ['ImpactAnalysis', 'Approval', 'Scheduled', 'Implemented', 'Released']) {
+      await jsonRequest(apiBase, `/api/v1/changes/${eco.id}/transitions`, 'POST', { target_state: state, reason: state }, { 'If-Match': `"${version}"`, 'Idempotency-Key': `${number}-${state}` });
+      version += 1;
+      if (state === 'Approval') {
+        const [approval] = await jsonRequest(apiBase, '/api/v1/approvals/inbox');
+        await jsonRequest(apiBase, `/api/v1/approvals/${approval.id}/decisions`, 'POST', { decision: 'Approve', reason: 'e2e approved' }, { 'If-Match': '"1"', 'Idempotency-Key': `${number}-approve` });
+      }
+    }
+  }
+  const rlNumber = `E2E-RL-${runId}`;
+  const rlEcoB = `ECO-E2E-RL-B-${runId}`;
+  const rlChild1 = await partAndRevision(`E2E-RL1-${runId}`, 'Redline child 1');
+  const rlChild2 = await partAndRevision(`E2E-RL2-${runId}`, 'Redline child 2');
+  const rlAsm = await partAndRevision(rlNumber, 'Redline Assembly');
+  await jsonRequest(apiBase, `/api/v1/revisions/${rlAsm.revision.id}/bom-lines`, 'POST', { child_revision_id: rlChild1.revision.id, find_number: '0010', quantity: '1', reference_designators: 'R1' });
+  await jsonRequest(apiBase, `/api/v1/revisions/${rlAsm.revision.id}/bom-lines`, 'POST', { child_revision_id: rlChild2.revision.id, find_number: '0020', quantity: '1' });
+  await releaseRevision(rlAsm.revision, `ECO-E2E-RL-A-${runId}`);
+  const rlRevB = await jsonRequest(apiBase, `/api/v1/parts/${rlAsm.part.id}/revisions`, 'POST', { revision: 'B' });
+  await jsonRequest(apiBase, `/api/v1/revisions/${rlRevB.id}/bom-lines`, 'POST', { child_revision_id: rlChild1.revision.id, find_number: '0010', quantity: '1', reference_designators: 'R1,R2' });
+  await jsonRequest(apiBase, `/api/v1/revisions/${rlRevB.id}/bom-lines`, 'POST', { child_revision_id: rlChild2.revision.id, find_number: '0025', quantity: '1' });
+  await releaseRevision(rlRevB, rlEcoB);
+
   mockOidc = await startMockOidcProvider(oidcPort, webBase);
 
   start('web', process.execPath, [path.join(webDir, 'node_modules', 'vite', 'bin', 'vite.js'), '--config', path.join(webDir, 'vite.config.ts'), '--host', '127.0.0.1', '--port', String(webPort), '--strictPort'], {
@@ -338,6 +367,24 @@ async function main() {
   await clickByText('.table-link', changeNumber);
   check('Change impact shown', await browserWait('Change impact', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(changeNumber)}) && document.body.innerText.includes(${JSON.stringify(topNumber)}) && document.body.innerText.includes(${JSON.stringify(childNumber)})`));
 
+  // Redline: ECO 상세에서 열기 → 재배번·참조지정자 변경·CSV 버튼
+  await clickByText('.sidebar nav button', '변경');
+  await browserWait('Redline ECO list', `document.body.innerText.includes(${JSON.stringify(rlEcoB)})`);
+  await clickByText('.table-link', rlEcoB);
+  await browserWait('Redline ECO workspace', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(rlEcoB)})`);
+  await clickByText('.table-link', 'Redline 열기');
+  check('ECO Redline shows moved find number', await browserWait('ECO Redline', `document.querySelector('.redline-panel')?.innerText.includes('0020 → 0025')`));
+  check('ECO Redline shows reference designator change', await cdp.evaluate(`document.querySelector('.redline-panel')?.innerText.includes('참조지정자')`));
+  check('ECO Redline offers CSV export', await cdp.evaluate(`[...document.querySelectorAll('.redline-panel button')].some(el => el.textContent.includes('CSV 내보내기'))`));
+  // Redline: 품목 작업공간에서 릴리스 리비전 직접 비교
+  await clickByText('.sidebar nav button', '제품');
+  await browserWait('Redline part list', `document.body.innerText.includes(${JSON.stringify(rlNumber)})`);
+  await clickByText('.table-link', rlNumber);
+  await browserWait('Redline part workspace', `document.querySelector('h1')?.innerText.includes(${JSON.stringify(rlNumber)})`);
+  check('Revision compare button enabled', await browserWait('Revision compare enabled', `(() => { const b = [...document.querySelectorAll('.object-actions button')].find(el => el.textContent.includes('리비전 비교')); return Boolean(b) && !b.disabled; })()`));
+  await clickByText('.object-actions button', '리비전 비교');
+  check('Part Redline shows moved find number', await browserWait('Part Redline', `document.querySelector('.redline-panel')?.innerText.includes('0020 → 0025')`));
+
   const screenshot = await cdp.send('Page.captureScreenshot', { format: 'png' });
   writeFileSync(path.join(resultsDir, 'browser-e2e-change-impact.png'), Buffer.from(screenshot.data, 'base64'));
   await clickByText('.profile', 'PL');
````
