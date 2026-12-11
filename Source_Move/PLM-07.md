# PLM-07 — PLM-06 이후 증분 개발 내용

- 기준 커밋: `a301d2c` (PLM-06 이후 코드 기준선)
- 결과 커밋: `b0c9943` (Codex DEC-QP-002 검토 기록 포함, 현재 로컬 HEAD)
- 공통 기준: `greeme99/Project_document` 05 통합개발계획·06 승인 ADR을 PLM 지침에 반영
- 증분 1: project_ids 없는 사용자의 DB 검색에서 project 품목·문서가 노출되던 결함 수정 및 회귀시험
- 증분 2: DEC-QP-002 R1–R8 Codex 검토. PLM API·스키마 추가 변경 없음. R5 중앙 Event Schema 정합을 O2 전 Claude/Platform 후속으로 기록
- 검증: 검색 시험 5개, API 전체 31개, Ruff format 및 `test_search.py` lint 통과
- 제한: QMS B-03은 기존 7/7 유지, 재실행에 필요한 QMS PostgreSQL·Mock IdP를 A-PC에서 기동하지 않음. Docker·실 Keycloak은 보류
- 변경 파일은 기준 커밋 이후 unified diff이며 신규 소스 파일은 없음

## 변경 파일 목록

- 수정: `AGENTS.md`
- 수정: `apps/api/src/axplm/main.py`
- 수정: `apps/api/tests/test_search.py`
- 수정: `domains/core/checklist.md`
- 수정: `domains/core/context-notes.md`

## 수정 파일 증분

```diff
diff --git a/AGENTS.md b/AGENTS.md
index c787afa..ea39e5b 100644
--- a/AGENTS.md
+++ b/AGENTS.md
@@ -40,6 +40,15 @@
 - 인증은 OIDC/Keycloak과 `@ax/auth`를 사용하고 자체 인증·사용자 테이블을 만들지 않는다.
 - 완료 전 관련 테스트, 타입체크, 빌드를 실행하고 `context-notes.md`에 결정과 검증 결과를 기록한다.
 
+## AX-EP 공통 엔지니어링 규칙 보완
+
+- 공통 기준 정본은 `Project_document` 저장소의 05 통합개발계획과 06 Platform Standard ADR이다. 06은 Approved/Baselined ADR-002(NestJS + Prisma 6 + PostgreSQL), ADR-004(REST + OpenAPI 3.1, RFC 9457, Idempotency-Key, Contract-First), ADR-006(OIDC/Keycloak 공통 인증), ADR-017(PLM 소유권·경계)을 정의한다.
+- PLM은 제품·품목·EBOM·Revision·ECR/ECO 원본 소유자다. 다른 도메인 DB에 FK·직접 JOIN·Dual Write를 두지 않고 승인된 API/Event로 참조한다. `Project_document/**`는 Claude/Platform Team 소유이며 변경 요청만 남긴다.
+- 비단순 변경은 목표·범위·완료 검증을 먼저 정하고 `checklist.md`와 `context-notes.md`를 관리한다. 구현은 최소 변경으로 하고 완료 전 diff와 관련 검증을 수행한다. 관통 시험은 업무 API 경유를 확인하고 DB 직접 주입을 완료로 세지 않으며 SKIP은 PASS로 계산하지 않는다.
+- 보안 변경은 외부 입력 검증, 인증과 인가의 분리 확인, 매개변수화된 SQL·shell·template 사용을 적용한다. 시크릿·개인정보는 읽거나 출력·로그·메모리에 남기지 않는다.
+- 현재 API 런타임은 FastAPI·SQLAlchemy로 ADR-002의 승인된 NestJS·Prisma 6 목표와 다르다. 기존 런타임의 결함은 필요한 범위에서 최소 수정할 수 있지만, 신규 기능 확장이나 스택 전환은 승인된 계획 없이 추가하지 않는다.
+- 역할 충돌 시 사용자의 현재 지시와 루트 `AGENTS.md`의 Claude 주도 협업 경계를 따른다. 구형 문서의 다른 오케스트레이터 지정은 현재 역할을 바꾸지 않는다.
+
 <!-- hermes-growing-agent:start version=1.1.0 -->
 ## Hermes Growing Agent
 
diff --git a/apps/api/src/axplm/main.py b/apps/api/src/axplm/main.py
index 254eb1e..63b9fd2 100644
--- a/apps/api/src/axplm/main.py
+++ b/apps/api/src/axplm/main.py
@@ -1372,6 +1372,9 @@ def search_parts(
                     Document.project_id.in_(principal.project_ids),
                 )
             )
+        else:
+            part_statement = part_statement.where(PartMaster.project_id.is_(None))
+            document_statement = document_statement.where(Document.project_id.is_(None))
     records = [*db.scalars(part_statement).all(), *db.scalars(document_statement).all()]
     return {"items": [render(record) for record in records[:limit]], "mode": search_mode}
 
diff --git a/apps/api/tests/test_search.py b/apps/api/tests/test_search.py
index e090805..1ce6f2f 100644
--- a/apps/api/tests/test_search.py
+++ b/apps/api/tests/test_search.py
@@ -79,6 +79,67 @@ def test_search_revalidates_opensearch_hits_against_database_scope(client, admin
     assert [item["number"] for item in response.json()["items"]] == ["SEARCH-A"]
 
 
+def test_database_search_excludes_project_records_without_project_scope(client, admin_headers):
+    site = client.post(
+        "/api/v1/sites", headers=admin_headers, json={"code": "SP", "name": "Search Site"}
+    ).json()
+
+    def create_part(number, project_id=None):
+        return client.post(
+            "/api/v1/parts",
+            headers=admin_headers,
+            json={
+                "part_number": number,
+                "name": "Scoped search sample",
+                "classification": "PCB",
+                "site_id": site["id"],
+                "project_id": project_id,
+            },
+        ).json()
+
+    visible = create_part("SCOPE-PUBLIC")
+    hidden = create_part("SCOPE-PROJECT", "PROJECT-A")
+    visible_document = client.post(
+        "/api/v1/documents",
+        headers=admin_headers,
+        json={
+            "document_number": "DOC-PUBLIC",
+            "title": "Scoped document sample",
+            "classification": "SPECIFICATION",
+            "site_id": site["id"],
+        },
+    ).json()
+    hidden_document = client.post(
+        "/api/v1/documents",
+        headers=admin_headers,
+        json={
+            "document_number": "DOC-PROJECT",
+            "title": "Scoped document sample",
+            "classification": "SPECIFICATION",
+            "site_id": site["id"],
+            "project_id": "PROJECT-A",
+        },
+    ).json()
+    scoped_headers = {
+        "X-User-ID": "site-user",
+        "X-Roles": "designer",
+        "X-Site-IDs": site["id"],
+    }
+
+    assert client.get(f"/api/v1/parts/{hidden['id']}", headers=scoped_headers).status_code == 404
+    assert (
+        client.get(f"/api/v1/documents/{hidden_document['id']}", headers=scoped_headers).status_code
+        == 404
+    )
+    response = client.get("/api/v1/search?q=Scoped", headers=scoped_headers)
+
+    assert response.status_code == 200
+    assert [(item["object_type"], item["number"]) for item in response.json()["items"]] == [
+        ("PartMaster", visible["part_number"]),
+        ("Document", visible_document["document_number"]),
+    ]
+
+
 def test_search_degrades_to_database_and_includes_documents(client, admin_headers):
     document = client.post(
         "/api/v1/documents",
diff --git a/domains/core/checklist.md b/domains/core/checklist.md
index 2acf493..b44e75a 100644
--- a/domains/core/checklist.md
+++ b/domains/core/checklist.md
@@ -126,3 +126,18 @@
 - [x] MES 기준 헤더·좌측 메뉴·업무 캔버스·KPI 카드 적용.
 - [x] PLM 제품·Revision 업무 흐름 유지 확인.
 - [x] 타입검사·빌드·로컬 화면 확인과 결과 기록.
+
+## 2026-12-04 B-06 R9 project 검색 범위
+
+- [x] AX-EP Project_document 공통 기준(ADR-002·004·006·017·021·022) 확인 및 PLM AGENTS 반영.
+- [x] project_ids 없는 사용자의 DB 검색 누출을 회귀시험으로 재현(기존 검색 대상에서 project part 반환).
+- [x] DB 검색 fallback을 상세조회와 같은 project 범위로 제한(parts·documents).
+- [x] 검색 회귀시험 통과(5 passed).
+- [x] API 전체 31개 시험 통과. B-03은 필요한 QMS PostgreSQL·Mock IdP 실행 전제 확인; A-PC hold 범위는 재기동하지 않고 기존 7/7 결과 유지.
+- [x] 최종 diff 검토: 검색 fallback 외 동작 변경 없이 최소 SQL 조건 2개와 회귀시험만 포함. Ruff format·검색 테스트 lint·diff 검사 통과.
+
+## 2026-12-04 B-07 DEC-QP-002 Codex 검토
+
+- [x] R1–R8과 현행 PLM 필드·BOM·분류 계약 대조.
+- [x] R5 구현 이벤트와 중앙 Event Schema·ADR 표기의 불일치 확인 및 Claude 후속 전달.
+- [x] PLM API·스키마 변경 없이 DEC-QP-002 검토 승인 및 context-notes 기록.
diff --git a/domains/core/context-notes.md b/domains/core/context-notes.md
index b6d86d0..e760198 100644
--- a/domains/core/context-notes.md
+++ b/domains/core/context-notes.md
@@ -329,3 +329,18 @@ CTF 지원팀(Codex)의 PLM G0 개발계획을 검토·승인했다. ADR·소유
 - 계약 불일치 조율: `collab/qms-plm/decisions/DEC-QP-001-master-data-interface.md`(DRAFT). 1단계는 QMS가 PLM 기존 계약에 맞추며 PLM 코드 변경 없음.
 - Codex 비가동 승계: `collab/qms-plm/handoff/2026-12-03-codex-to-claude.md`. Claude는 `claude/<보드ID>` 브랜치만 사용, 기존 미커밋 파일 미변경.
 
+
+## 2026-12-04 Project_document 공통 기준 및 B-06 R9
+
+- 공통 기준 정본은 사용자가 지정한 `greeme99/Project_document` 저장소다. 읽기 체크아웃 기준은 `a86765e`(2026-11-27)이며, 06 Platform Standard ADR의 ADR-002·004·006·017·021·022 및 05 통합개발계획을 확인했다.
+- PLM AGENTS에 승인 ADR, 데이터 소유 경계, 보안 점검, 관통시험 판정 기준을 요약 반영했다. 현재 FastAPI·SQLAlchemy 런타임이 ADR-002의 NestJS·Prisma 6 목표와 다르므로 이번 수정은 기존 runtime defect로 범위를 제한하고 스택 전환은 포함하지 않는다.
+- B-06/R9 재현: project_ids 없는 비관리자 주체가 같은 site의 project part를 상세조회하면 404지만 DB 검색은 반환했다.
+- DB 검색 fallback에서 project_ids가 비어 있으면 PartMaster와 Document 모두 `project_id IS NULL`로 제한했다. project scope가 있는 사용자 및 관리자는 기존 동작을 유지한다.
+- 회귀시험 `apps/api/tests/test_search.py` 5개와 API 전체 31개 시험 통과. B-03 재실행은 QMS PostgreSQL·Mock IdP 실행이 필요한 것으로 확인해 A-PC에서 기동하지 않았다. 기존 B-03 7/7 결과를 유지하며 Docker·실 Keycloak 검증은 보류한다.
+- Ruff format 검사와 `test_search.py` lint 통과. 전체 `main.py` lint는 변경과 무관한 기존 import 순서 I001 1건을 보고해 이번 범위에 포함하지 않았다.
+
+## 2026-12-04 DEC-QP-002 Codex 검토
+
+- R1–R8의 사용자 승인 결론은 현행 PLM API와 일치하며, PLM API·스키마 확장 없이 B-04를 닫는 데 동의했다. R1 project 제한은 B-06/R9와 일치한다.
+- R5는 현재 PLM 코드/AsyncAPI의 `com.axplm.product.released.v1`를 유지한다. 중앙 event-schema 및 ADR-017·DEC-QP-001에는 `com.ax.plm.revision.released.v1`가 남아 있어 서로 다르다.
+- DEC-QP-002와 B-07 기록에 따라 O2 전 Claude/Platform이 중앙 정본·기존 결정 문서를 정합해야 한다. PLM 코드는 바꾸지 않는다. 상세: `../../../collab/qms-plm/decisions/DEC-QP-002-master-data-phase2.md`.
````
