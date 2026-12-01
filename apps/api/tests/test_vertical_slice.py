import asyncio

from sqlalchemy import func, select

from axplm.database import SessionLocal
from axplm.file_scanner import ScanObservation, process_once
from axplm.models import AuditEvent, BomBaseline, FileUploadSession, FileVersion, OutboxEvent
from axplm.outbox import dispatch_once


def create_part_with_revision(client, headers, number, revision="A"):
    part_response = client.post(
        "/api/v1/parts",
        headers=headers,
        json={
            "part_number": number,
            "name": f"Part {number}",
            "classification": "ELECTRONIC",
        },
    )
    assert part_response.status_code == 201, part_response.text
    part = part_response.json()
    revision_response = client.post(
        f"/api/v1/parts/{part['id']}/revisions",
        headers=headers,
        json={"revision": revision, "attributes": {"manufacturer": "AX"}},
    )
    assert revision_response.status_code == 201, revision_response.text
    return part, revision_response.json()


def test_health_and_openapi(client):
    assert client.get("/health").json()["status"] == "ok"
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "AX-PLM API"
    assert "/api/v1/parts" in schema["paths"]


def test_part_number_is_unique_and_normalized(client, admin_headers):
    first, _ = create_part_with_revision(client, admin_headers, "r-100")
    assert first["part_number"] == "R-100"

    duplicate = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_number": "R-100",
            "name": "Duplicate",
            "classification": "ELECTRONIC",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "PART_NUMBER_EXISTS"


def test_revision_transition_requires_current_etag(client, admin_headers):
    _, revision = create_part_with_revision(client, admin_headers, "PCB-001")
    path = f"/api/v1/revisions/{revision['id']}/transitions"

    missing = client.post(
        path,
        headers=admin_headers,
        json={"target_state": "Review", "reason": "Ready for review"},
    )
    assert missing.status_code == 428

    changed = client.post(
        path,
        headers={**admin_headers, "If-Match": '"1"'},
        json={"target_state": "Review", "reason": "Ready for review"},
    )
    assert changed.status_code == 200
    assert changed.json()["state"] == "Review"
    assert changed.headers["etag"] == '"2"'

    stale = client.post(
        path,
        headers={**admin_headers, "If-Match": '"1"'},
        json={"target_state": "InWork", "reason": "Needs correction"},
    )
    assert stale.status_code == 412
    assert stale.json()["details"]["current_etag"] == '"2"'


def test_bom_explosion_and_cycle_prevention(client, admin_headers):
    _, top = create_part_with_revision(client, admin_headers, "ASM-001")
    _, board = create_part_with_revision(client, admin_headers, "PCB-002")
    _, component = create_part_with_revision(client, admin_headers, "IC-001")

    top_to_board = client.post(
        f"/api/v1/revisions/{top['id']}/bom-lines",
        headers=admin_headers,
        json={
            "child_revision_id": board["id"],
            "find_number": "0010",
            "quantity": "2",
            "unit": "EA",
        },
    )
    assert top_to_board.status_code == 201
    board_to_component = client.post(
        f"/api/v1/revisions/{board['id']}/bom-lines",
        headers=admin_headers,
        json={
            "child_revision_id": component["id"],
            "find_number": "0010",
            "quantity": "4",
            "unit": "EA",
        },
    )
    assert board_to_component.status_code == 201

    explosion = client.get(f"/api/v1/revisions/{top['id']}/bom/explosion", headers=admin_headers)
    assert explosion.status_code == 200
    rows = explosion.json()
    assert len(rows) == 2
    component_row = next(row for row in rows if row["child_revision_id"] == component["id"])
    assert component_row["depth"] == 2
    assert component_row["cumulative_quantity"] == "8.0000000000000000"

    revisions = client.get(
        f"/api/v1/parts/{top['part_master_id']}/revisions", headers=admin_headers
    )
    assert revisions.status_code == 200
    assert revisions.json()[0]["id"] == top["id"]
    direct_lines = client.get(f"/api/v1/revisions/{top['id']}/bom-lines", headers=admin_headers)
    assert direct_lines.status_code == 200
    assert [line["child_revision_id"] for line in direct_lines.json()] == [board["id"]]

    cycle = client.post(
        f"/api/v1/revisions/{component['id']}/bom-lines",
        headers=admin_headers,
        json={
            "child_revision_id": top["id"],
            "find_number": "0090",
            "quantity": "1",
            "unit": "EA",
        },
    )
    assert cycle.status_code == 409
    assert cycle.json()["code"] == "BOM_CYCLE"


def test_eco_release_is_audited_baselined_and_idempotent(client, admin_headers):
    _, revision = create_part_with_revision(client, admin_headers, "ASM-RELEASE")
    revision_path = f"/api/v1/revisions/{revision['id']}/transitions"
    review = client.post(
        revision_path,
        headers={**admin_headers, "If-Match": '"1"'},
        json={"target_state": "Review", "reason": "Review complete"},
    )
    assert review.status_code == 200

    created = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECO-2026-0001",
            "change_type": "ECO",
            "title": "Release assembly",
            "reason": "Initial production release",
            "affected_revision_ids": [revision["id"]],
        },
    )
    assert created.status_code == 201
    change = created.json()
    change_path = f"/api/v1/changes/{change['id']}/transitions"
    version = 1
    last_key = None
    last_payload = None
    for index, state in enumerate(
        ["ImpactAnalysis", "Approval", "Scheduled", "Implemented", "Released"], start=1
    ):
        last_key = f"transition-{index}"
        last_payload = {"target_state": state, "reason": f"Move to {state}"}
        response = client.post(
            change_path,
            headers={
                **admin_headers,
                "If-Match": f'"{version}"',
                "Idempotency-Key": last_key,
            },
            json=last_payload,
        )
        assert response.status_code == 200, response.text
        version += 1
        assert response.json()["state"] == state
        if state == "Approval":
            inbox = client.get("/api/v1/approvals/inbox", headers=admin_headers)
            assert inbox.status_code == 200
            approval = inbox.json()[0]
            decision = client.post(
                f"/api/v1/approvals/{approval['id']}/decisions",
                headers={
                    **admin_headers,
                    "If-Match": '"1"',
                    "Idempotency-Key": "approve-release",
                },
                json={"decision": "Approve", "reason": "Production release approved"},
            )
            assert decision.status_code == 200
            assert decision.json()["status"] == "Approved"

    replay = client.post(
        change_path,
        headers={
            **admin_headers,
            "If-Match": '"1"',
            "Idempotency-Key": last_key,
        },
        json=last_payload,
    )
    assert replay.status_code == 200
    assert replay.headers["idempotency-replayed"] == "true"
    assert replay.json()["state"] == "Released"

    released = client.get(f"/api/v1/revisions/{revision['id']}", headers=admin_headers)
    assert released.json()["state"] == "Released"
    immutable = client.post(
        f"/api/v1/revisions/{revision['id']}/bom-lines",
        headers=admin_headers,
        json={
            "child_revision_id": revision["id"],
            "find_number": "0010",
            "quantity": "1",
        },
    )
    assert immutable.status_code == 409
    assert immutable.json()["code"] == "RELEASED_REVISION_IMMUTABLE"

    with SessionLocal() as db:
        assert db.scalar(select(func.count(BomBaseline.id))) == 1
        assert db.scalar(select(func.count(OutboxEvent.id))) == 1
        assert (
            db.scalar(
                select(func.count(AuditEvent.id)).where(AuditEvent.action == "revision.released")
            )
            == 1
        )


def test_change_impact_includes_upstream_and_downstream_bom(client, admin_headers):
    _, top = create_part_with_revision(client, admin_headers, "IMPACT-TOP")
    _, affected = create_part_with_revision(client, admin_headers, "IMPACT-AFFECTED")
    _, child = create_part_with_revision(client, admin_headers, "IMPACT-CHILD")
    for parent, component, find_number in (
        (top, affected, "0010"),
        (affected, child, "0020"),
    ):
        response = client.post(
            f"/api/v1/revisions/{parent['id']}/bom-lines",
            headers=admin_headers,
            json={
                "child_revision_id": component["id"],
                "find_number": find_number,
                "quantity": "1",
            },
        )
        assert response.status_code == 201, response.text

    change = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECR-IMPACT-1",
            "change_type": "ECR",
            "title": "Assess component change",
            "reason": "Supplier process changed",
            "affected_revision_ids": [affected["id"]],
        },
    ).json()
    impact = client.get(f"/api/v1/changes/{change['id']}/impact", headers=admin_headers)
    assert impact.status_code == 200, impact.text
    body = impact.json()
    assert body["counts"] == {"affected": 1, "upstream": 1, "downstream": 1}
    keyed = {(item["part_number"], item["relation"]) for item in body["items"]}
    assert keyed == {
        ("IMPACT-AFFECTED", "affected"),
        ("IMPACT-TOP", "upstream"),
        ("IMPACT-CHILD", "downstream"),
    }
    change_list = client.get("/api/v1/changes", headers=admin_headers)
    assert change_list.status_code == 200
    assert change_list.json()["items"][0]["change_number"] == "ECR-IMPACT-1"


def test_approval_inbox_gates_change_progression(client, admin_headers):
    _, revision = create_part_with_revision(client, admin_headers, "APPROVAL-PART")
    change = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECR-APPROVAL-1",
            "change_type": "ECR",
            "title": "Approval gate",
            "reason": "Verify controlled approval",
            "affected_revision_ids": [revision["id"]],
        },
    ).json()
    path = f"/api/v1/changes/{change['id']}/transitions"
    for version, target in ((1, "Submitted"), (2, "Review")):
        response = client.post(
            path,
            headers={
                **admin_headers,
                "If-Match": f'"{version}"',
                "Idempotency-Key": f"to-{target}",
            },
            json={"target_state": target, "reason": f"Move to {target}"},
        )
        assert response.status_code == 200

    blocked = client.post(
        path,
        headers={
            **admin_headers,
            "If-Match": '"3"',
            "Idempotency-Key": "premature-approval",
        },
        json={"target_state": "Approved", "reason": "Attempt without decision"},
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "APPROVAL_REQUIRED"

    inbox = client.get("/api/v1/approvals/inbox", headers=admin_headers).json()
    assert len(inbox) == 1
    approval = inbox[0]
    decided = client.post(
        f"/api/v1/approvals/{approval['id']}/decisions",
        headers={
            **admin_headers,
            "If-Match": '"1"',
            "Idempotency-Key": "approval-decision-1",
        },
        json={"decision": "Approve", "reason": "Impact evidence accepted"},
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "Approved"
    assert client.get("/api/v1/approvals/inbox", headers=admin_headers).json() == []

    completed = client.post(
        path,
        headers={
            **admin_headers,
            "If-Match": '"3"',
            "Idempotency-Key": "complete-approval",
        },
        json={"target_state": "Approved", "reason": "Approval recorded"},
    )
    assert completed.status_code == 200
    assert completed.json()["state"] == "Approved"


def test_digital_thread_links_documents_changes_and_audit(client, admin_headers):
    _, revision = create_part_with_revision(client, admin_headers, "THREAD-PART")
    document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "DWG-THREAD-1",
            "title": "Thread Part Drawing",
            "classification": "DRAWING",
        },
    ).json()
    document_revision = client.post(
        f"/api/v1/documents/{document['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A", "description": "Initial drawing"},
    ).json()
    relation = client.post(
        "/api/v1/object-relations",
        headers=admin_headers,
        json={
            "source_type": "PartRevision",
            "source_id": revision["id"],
            "target_type": "DocumentRevision",
            "target_id": document_revision["id"],
            "relation_type": "Drawing",
        },
    )
    assert relation.status_code == 201, relation.text
    change = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECR-THREAD-1",
            "change_type": "ECR",
            "title": "Thread change",
            "reason": "Validate product context",
            "affected_revision_ids": [revision["id"]],
        },
    )
    assert change.status_code == 201

    thread = client.get(f"/api/v1/revisions/{revision['id']}/digital-thread", headers=admin_headers)
    assert thread.status_code == 200, thread.text
    body = thread.json()
    assert body["documents"][0]["document_number"] == "DWG-THREAD-1"
    assert body["documents"][0]["relation_type"] == "Drawing"
    assert body["changes"][0]["change_number"] == "ECR-THREAD-1"
    assert any(event["action"] == "revision.created" for event in body["audit_events"])


def test_ai_is_fail_closed_and_respects_scope(client):
    headers = {
        "X-User-ID": "designer-1",
        "X-Roles": "designer",
        "X-Site-IDs": "SITE-A",
        "X-Project-IDs": "PROJECT-A",
    }
    denied = client.post(
        "/api/v1/ai/query",
        headers=headers,
        json={"question": "Summarize the BOM", "site_ids": ["SITE-B"]},
    )
    assert denied.status_code == 403
    assert denied.json()["code"] == "AI_SCOPE_DENIED"

    disabled = client.post(
        "/api/v1/ai/query",
        headers=headers,
        json={"question": "Summarize the BOM", "site_ids": ["SITE-A"]},
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"
    assert disabled.json()["citations"] == []


def test_site_scope_hides_parts_and_changes(client, admin_headers):
    site_a = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "A", "name": "Site A"}
    ).json()
    site_b = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "B", "name": "Site B"}
    ).json()
    part_response = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_number": "SITE-B-ONLY",
            "name": "Restricted Part",
            "classification": "ASSEMBLY",
            "site_id": site_b["id"],
        },
    )
    part = part_response.json()
    revision = client.post(
        f"/api/v1/parts/{part['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A"},
    ).json()
    change = client.post(
        "/api/v1/changes",
        headers=admin_headers,
        json={
            "change_number": "ECR-SITE-B",
            "change_type": "ECR",
            "title": "Restricted change",
            "reason": "Site B only",
            "affected_revision_ids": [revision["id"]],
        },
    ).json()

    site_a_headers = {
        "X-User-ID": "site-a-user",
        "X-Roles": "designer",
        "X-Site-IDs": site_a["id"],
    }
    assert client.get(f"/api/v1/parts/{part['id']}", headers=site_a_headers).status_code == 404
    assert client.get(f"/api/v1/changes/{change['id']}", headers=site_a_headers).status_code == 404

    denied_create = client.post(
        "/api/v1/parts",
        headers=site_a_headers,
        json={
            "part_number": "CROSS-SITE",
            "name": "Cross site",
            "classification": "OTHER",
            "site_id": site_b["id"],
        },
    )
    assert denied_create.status_code == 403
    assert denied_create.json()["code"] == "SITE_SCOPE_DENIED"


def test_non_admin_without_scope_is_fail_closed(client, admin_headers):
    site = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "SEC", "name": "Secure Site"}
    ).json()
    part = client.post(
        "/api/v1/parts",
        headers=admin_headers,
        json={
            "part_number": "SECURE-ONLY",
            "name": "Scoped part",
            "classification": "ELECTRONIC",
            "site_id": site["id"],
        },
    ).json()
    no_scope_headers = {"X-User-ID": "missing-claims", "X-Roles": "designer"}

    assert client.get("/api/v1/sites", headers=no_scope_headers).json() == []
    assert client.get("/api/v1/parts", headers=no_scope_headers).json()["items"] == []
    assert client.get(f"/api/v1/parts/{part['id']}", headers=no_scope_headers).status_code == 404
    assert client.get("/api/v1/search?q=SECURE", headers=no_scope_headers).json()["items"] == []
    denied_create = client.post(
        "/api/v1/parts",
        headers=no_scope_headers,
        json={
            "part_number": "NO-SCOPE",
            "name": "Denied",
            "classification": "OTHER",
        },
    )
    assert denied_create.status_code == 403
    assert denied_create.json()["code"] == "SITE_SCOPE_DENIED"
    denied_ai = client.post(
        "/api/v1/ai/query",
        headers=no_scope_headers,
        json={"question": "Show all products"},
    )
    assert denied_ai.status_code == 403
    assert denied_ai.json()["code"] == "AI_SCOPE_DENIED"


def test_document_file_version_and_release_are_controlled(client, admin_headers):
    document_response = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "DWG-1001",
            "title": "Main PCB Assembly Drawing",
            "classification": "DRAWING",
        },
    )
    assert document_response.status_code == 201
    document = document_response.json()
    revision = client.post(
        f"/api/v1/documents/{document['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A", "description": "Initial drawing"},
    ).json()
    scanner_headers = {"X-User-ID": "scanner-worker", "X-Roles": "file_scanner"}

    infected_upload = client.post(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        headers=admin_headers,
        json={
            "file_name": "infected.step",
            "expected_sha256": "a" * 64,
            "expected_size_bytes": 1024,
            "content_type": "model/step",
        },
    )
    assert infected_upload.status_code == 201, infected_upload.text
    assert infected_upload.json()["upload_url"].startswith("http://object-storage.test/")

    human_cannot_mark_clean = client.post(
        f"/api/v1/file-upload-sessions/{infected_upload.json()['id']}/scan-result",
        headers=admin_headers,
        json={
            "status": "CLEAN",
            "observed_sha256": "a" * 64,
            "observed_size_bytes": 1024,
        },
    )
    assert human_cannot_mark_clean.status_code == 403

    infected = client.post(
        f"/api/v1/file-upload-sessions/{infected_upload.json()['id']}/scan-result",
        headers=scanner_headers,
        json={
            "status": "INFECTED",
            "observed_sha256": "a" * 64,
            "observed_size_bytes": 1024,
            "error": "EICAR-Test-Signature",
        },
    )
    assert infected.status_code == 200
    assert infected.json()["upload_session"]["status"] == "INFECTED"
    assert infected.json()["file_version"] is None

    clean_upload = client.post(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        headers=admin_headers,
        json={
            "file_name": "main-pcb.step",
            "expected_sha256": "b" * 64,
            "expected_size_bytes": 4096,
            "content_type": "model/step",
        },
    )
    clean = client.post(
        f"/api/v1/file-upload-sessions/{clean_upload.json()['id']}/scan-result",
        headers=scanner_headers,
        json={
            "status": "CLEAN",
            "observed_sha256": "b" * 64,
            "observed_size_bytes": 4096,
            "promoted_object_key": (
                f"documents/{document['id']}/{revision['id']}/"
                f"{clean_upload.json()['id']}/main-pcb.step"
            ),
        },
    )
    assert clean.status_code == 200
    assert clean.json()["file_version"]["version"] == 1
    assert clean.json()["file_version"]["sha256"] == "b" * 64

    transition_path = f"/api/v1/document-revisions/{revision['id']}/transitions"
    review = client.post(
        transition_path,
        headers={**admin_headers, "If-Match": '"1"'},
        json={"target_state": "Review", "reason": "Checked by document owner"},
    )
    assert review.status_code == 200
    released = client.post(
        transition_path,
        headers={**admin_headers, "If-Match": '"2"'},
        json={"target_state": "Released", "reason": "Approved for production"},
    )
    assert released.status_code == 200
    assert released.json()["state"] == "Released"

    immutable = client.post(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        headers=admin_headers,
        json={
            "file_name": "replacement.step",
            "expected_sha256": "c" * 64,
            "expected_size_bytes": 4096,
            "content_type": "model/step",
        },
    )
    assert immutable.status_code == 409
    assert immutable.json()["code"] == "RELEASED_DOCUMENT_IMMUTABLE"


def test_file_scanner_promotes_only_clean_verified_content(client, admin_headers):
    document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "SCAN-1001",
            "title": "Scanner integration fixture",
            "classification": "TEST",
        },
    ).json()
    revision = client.post(
        f"/api/v1/documents/{document['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A"},
    ).json()
    content = b"controlled-file-content"
    import hashlib

    digest = hashlib.sha256(content).hexdigest()
    upload = client.post(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        headers=admin_headers,
        json={
            "file_name": "controlled.txt",
            "expected_sha256": digest,
            "expected_size_bytes": len(content),
            "content_type": "text/plain",
        },
    ).json()

    class MemoryStorage:
        def __init__(self):
            self.objects = {upload["object_key"]: content}
            self.copies = []

        def iter_object(self, object_key):
            yield self.objects[object_key]

        def copy_object(self, source_key, destination_key):
            self.objects[destination_key] = self.objects[source_key]
            self.copies.append((source_key, destination_key))

        def remove_object(self, object_key):
            self.objects.pop(object_key)

    class CleanScanner:
        def scan(self, chunks):
            observed = b"".join(chunks)
            return ScanObservation("CLEAN", hashlib.sha256(observed).hexdigest(), len(observed))

    storage = MemoryStorage()
    assert process_once(storage, CleanScanner()) == (1, 0)
    assert len(storage.copies) == 1
    assert upload["object_key"] not in storage.objects
    with SessionLocal() as db:
        stored_session = db.get(FileUploadSession, upload["id"])
        stored_file = db.scalar(
            select(FileVersion).where(FileVersion.upload_session_id == upload["id"])
        )
        assert stored_session.status == "CLEAN"
        assert stored_file.sha256 == digest
        assert stored_file.object_key.startswith("documents/")


def test_outbox_dispatches_with_stable_message_id():
    with SessionLocal() as db:
        event = OutboxEvent(
            event_type="com.axplm.product.released.v1",
            aggregate_type="ECO",
            aggregate_id="eco-1",
            payload={"specversion": "1.0", "id": "event-1"},
        )
        db.add(event)
        db.commit()
        event_id = event.id

    class RecordingPublisher:
        def __init__(self):
            self.messages = []

        async def publish(self, subject, payload, message_id):
            self.messages.append((subject, payload, message_id))

    publisher = RecordingPublisher()
    published, failed = asyncio.run(dispatch_once(publisher))
    assert (published, failed) == (1, 0)
    assert publisher.messages[0][2] == event_id
    with SessionLocal() as db:
        stored = db.get(OutboxEvent, event_id)
        assert stored.published_at is not None
        assert stored.last_error is None


def test_outbox_moves_exhausted_delivery_to_dead_letter():
    with SessionLocal() as db:
        event = OutboxEvent(
            event_type="com.axplm.product.released.v1",
            aggregate_type="ECO",
            aggregate_id="eco-2",
            payload={"specversion": "1.0", "id": "event-2"},
            attempt_count=7,
        )
        db.add(event)
        db.commit()
        event_id = event.id

    class FailingPublisher:
        async def publish(self, subject, payload, message_id):
            raise ConnectionError("NATS unavailable")

    published, failed = asyncio.run(dispatch_once(FailingPublisher()))
    assert (published, failed) == (0, 1)
    with SessionLocal() as db:
        stored = db.get(OutboxEvent, event_id)
        assert stored.attempt_count == 8
        assert stored.dead_lettered_at is not None
        assert "NATS unavailable" in stored.last_error
