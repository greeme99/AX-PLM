from datetime import timedelta
from urllib.parse import quote

import pytest
from sqlalchemy import select

from axplm.database import SessionLocal
from axplm.main import app
from axplm.models import AuditEvent, DocumentRevision, FileUploadSession, FileVersion, utc_now
from axplm.storage import get_object_storage

SCANNER = {"X-User-ID": "scanner-worker", "X-Roles": "file_scanner"}


class MemoryStorage:
    def __init__(self):
        self.objects = {}

    def presigned_put(self, object_key, expires):
        return f"http://object-storage.test/{object_key}"

    def iter_object(self, object_key):
        yield self.objects[object_key]


@pytest.fixture
def storage(client):
    memory = MemoryStorage()
    app.dependency_overrides[get_object_storage] = lambda: memory
    return memory


@pytest.fixture
def scoped(client, admin_headers):
    """사이트 A 문서 리비전과 그 사이트 범위의 설계자 두 명, 범위 밖 사용자."""
    site = client.post(
        "/api/v1/sites", headers=admin_headers, json={"code": "FC", "name": "File Site"}
    ).json()
    document = client.post(
        "/api/v1/documents",
        headers=admin_headers,
        json={
            "document_number": "FC-1",
            "title": "File control",
            "classification": "DRAWING",
            "site_id": site["id"],
        },
    ).json()
    revision = client.post(
        f"/api/v1/documents/{document['id']}/revisions",
        headers=admin_headers,
        json={"revision": "A"},
    ).json()

    def user(name, site_id=site["id"]):
        return {"X-User-ID": name, "X-Roles": "designer", "X-Site-IDs": site_id}

    return {
        "document": document,
        "revision": revision,
        "alice": user("alice"),
        "bob": user("bob"),
        "outsider": user("eve", "OTHER-SITE"),
    }


def start_upload(client, headers, revision_id, file_name="part.step", content_type="model/step"):
    return client.post(
        f"/api/v1/document-revisions/{revision_id}/upload-sessions",
        headers=headers,
        json={
            "file_name": file_name,
            "expected_sha256": "b" * 64,
            "expected_size_bytes": 4,
            "content_type": content_type,
        },
    )


def scan(client, upload, status, document_id, revision_id):
    body = {"status": status, "observed_sha256": "b" * 64, "observed_size_bytes": 4}
    if status == "CLEAN":
        body["promoted_object_key"] = (
            f"documents/{document_id}/{revision_id}/{upload['id']}/{upload['file_name']}"
        )
    else:
        body["error"] = "EICAR-Test-Signature"
    return client.post(
        f"/api/v1/file-upload-sessions/{upload['id']}/scan-result", headers=SCANNER, json=body
    )


@pytest.mark.parametrize(
    ("file_name", "content_type", "code"),
    [
        ("tool.exe", "application/octet-stream", "FILE_TYPE_NOT_ALLOWED"),
        ("README", "text/plain", "FILE_TYPE_NOT_ALLOWED"),
        (".pdf", "application/pdf", "FILE_TYPE_NOT_ALLOWED"),
        ("drawing.exe.pdf", "application/pdf", "FILE_TYPE_NOT_ALLOWED"),
        ("drawing.pdf", "image/png", "FILE_TYPE_MISMATCH"),
        ("a\u202etxt.pdf", "application/pdf", "INVALID_FILE_NAME"),
        ("a\nb.pdf", "application/pdf", "INVALID_FILE_NAME"),
        ("a:b.pdf", "application/pdf", "INVALID_FILE_NAME"),
        ("e\u0301.pdf", "application/pdf", "INVALID_FILE_NAME"),
    ],
)
def test_upload_rejects_disallowed_or_disguised_types(
    client, scoped, file_name, content_type, code
):
    response = start_upload(
        client, scoped["alice"], scoped["revision"]["id"], file_name, content_type
    )

    assert response.status_code == 422
    assert response.json()["code"] == code


@pytest.mark.parametrize(
    ("file_name", "content_type"),
    [
        ("spec.v2.PDF", "application/pdf"),
        ("model.dwg", "application/octet-stream"),
        ("notes.txt", "text/plain; charset=utf-8"),
        ("acme.com.pdf", "application/pdf"),
        ("run.sh.csv", "text/csv"),
    ],
)
def test_upload_accepts_allowed_types(client, scoped, file_name, content_type):
    response = start_upload(
        client, scoped["alice"], scoped["revision"]["id"], file_name, content_type
    )

    assert response.status_code == 201, response.text


def test_download_streams_clean_file_in_scope_and_audits(client, scoped, storage):
    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]
    upload = start_upload(client, scoped["alice"], revision_id, "도면 A.step").json()
    file_version = scan(client, upload, "CLEAN", document_id, revision_id).json()["file_version"]
    storage.objects[file_version["object_key"]] = b"STEP"
    path = f"/api/v1/file-versions/{file_version['id']}/content"

    response = client.get(path, headers=scoped["bob"])

    assert response.status_code == 200
    assert response.content == b"STEP"
    assert response.headers["content-disposition"] == (
        f"attachment; filename*=UTF-8''{quote('도면 A.step', safe='')}"
    )
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-security-policy"] == "sandbox; default-src 'none'"
    assert client.get(path, headers=scoped["outsider"]).status_code == 404
    assert (
        client.get("/api/v1/file-versions/nope/content", headers=scoped["bob"]).status_code == 404
    )
    with SessionLocal() as db:
        audit = db.scalar(select(AuditEvent).where(AuditEvent.action == "file_version.downloaded"))
        assert audit.actor == "bob"
        assert audit.entity_id == file_version["id"]


def test_download_refuses_non_clean_file(client, scoped, storage):
    with SessionLocal() as db:
        version = FileVersion(
            document_revision_id=scoped["revision"]["id"],
            version=1,
            file_name="bad.step",
            object_key="quarantine/bad.step",
            sha256="c" * 64,
            size_bytes=4,
            content_type="model/step",
            scan_status="INFECTED",
            created_by="legacy-import",
        )
        db.add(version)
        db.commit()
        version_id = version.id

    response = client.get(f"/api/v1/file-versions/{version_id}/content", headers=scoped["alice"])

    assert response.status_code == 409
    assert response.json()["code"] == "FILE_NOT_CLEAN"


def test_failed_upload_sessions_show_infected_error_and_expired_for_owner(client, scoped):
    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]
    infected = start_upload(client, scoped["alice"], revision_id).json()
    scan(client, infected, "INFECTED", document_id, revision_id)
    broken = start_upload(client, scoped["alice"], revision_id).json()
    mismatch = client.post(
        f"/api/v1/file-upload-sessions/{broken['id']}/scan-result",
        headers=SCANNER,
        json={
            "status": "CLEAN",
            "observed_sha256": "f" * 64,
            "observed_size_bytes": 4,
            "promoted_object_key": "documents/x",
        },
    )
    assert mismatch.status_code == 422
    stale = start_upload(client, scoped["alice"], revision_id).json()
    start_upload(client, scoped["alice"], revision_id)  # 아직 유효한 세션은 실패 목록에 없다
    with SessionLocal() as db:
        db.get(FileUploadSession, stale["id"]).expires_at = utc_now() - timedelta(minutes=1)
        db.commit()
    path = f"/api/v1/document-revisions/{revision_id}/upload-sessions/failed"

    owned = {item["id"]: item for item in client.get(path, headers=scoped["alice"]).json()}

    assert {owned[infected["id"]]["status"], owned[broken["id"]]["status"]} == {
        "INFECTED",
        "ERROR",
    }
    assert owned[stale["id"]]["status"] == "EXPIRED"
    assert len(owned) == 3
    assert client.get(path, headers=scoped["bob"]).json() == []  # 남의 세션은 보이지 않음
    assert client.get(path, headers=scoped["outsider"]).status_code == 404


def test_checkout_blocks_other_uploaders_until_checkin(client, scoped):
    revision_id = scoped["revision"]["id"]
    base = f"/api/v1/document-revisions/{revision_id}"

    held = client.post(f"{base}/checkout", headers=scoped["alice"])
    assert held.status_code == 200, held.text
    assert held.json()["held_by_me"] is True
    viewed = client.get(f"{base}/checkout", headers=scoped["bob"]).json()
    assert viewed["checked_out_by"] == "alice"
    assert viewed["held_by_me"] is False
    assert viewed["can_force_release"] is False

    blocked = start_upload(client, scoped["bob"], revision_id)
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "DOCUMENT_CHECKED_OUT"
    assert client.post(f"{base}/checkout", headers=scoped["bob"]).status_code == 409
    assert client.post(f"{base}/checkin", headers=scoped["bob"]).status_code == 409
    assert start_upload(client, scoped["alice"], revision_id).status_code == 201

    assert client.post(f"{base}/checkin", headers=scoped["alice"]).status_code == 200
    assert start_upload(client, scoped["bob"], revision_id).status_code == 201
    assert client.post(f"{base}/checkin", headers=scoped["alice"]).json()["code"] == (
        "NOT_CHECKED_OUT"
    )


def test_checkout_blocks_content_put_for_existing_session(client, scoped, storage):
    revision_id = scoped["revision"]["id"]
    bob_upload = start_upload(client, scoped["bob"], revision_id).json()
    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

    response = client.put(
        f"/api/v1/file-upload-sessions/{bob_upload['id']}/content",
        headers=scoped["bob"],
        content=b"STEP",
    )

    assert response.status_code == 409
    assert response.json()["code"] == "DOCUMENT_CHECKED_OUT"


def test_admin_force_release_requires_reason_and_is_audited(client, scoped, admin_headers):
    base = f"/api/v1/document-revisions/{scoped['revision']['id']}"
    client.post(f"{base}/checkout", headers=scoped["alice"])
    assert client.get(f"{base}/checkout", headers=admin_headers).json()["can_force_release"]

    denied = client.post(
        f"{base}/checkout/force-release", headers=scoped["bob"], json={"reason": "need it"}
    )
    assert denied.status_code == 403
    no_reason = client.post(f"{base}/checkout/force-release", headers=admin_headers, json={})
    assert no_reason.status_code == 422
    released = client.post(
        f"{base}/checkout/force-release", headers=admin_headers, json={"reason": "alice on leave"}
    )

    assert released.status_code == 200
    assert released.json()["checked_out_by"] is None
    with SessionLocal() as db:
        audit = db.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "document_revision.checkout_force_released"
            )
        )
        assert audit.reason == "alice on leave"
        assert audit.before == {"checked_out_by": "alice"}


def test_expired_checkout_no_longer_blocks(client, scoped):
    revision_id = scoped["revision"]["id"]
    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])
    with SessionLocal() as db:
        db.get(DocumentRevision, revision_id).checkout_expires_at = utc_now() - timedelta(seconds=1)
        db.commit()

    assert start_upload(client, scoped["bob"], revision_id).status_code == 201
    checkout = client.get(
        f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["bob"]
    ).json()
    assert checkout["checked_out_by"] is None
    assert client.post(
        f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["bob"]
    ).json()["held_by_me"]


def test_transition_releases_checkout_and_only_inwork_can_be_checked_out(
    client, scoped, admin_headers
):
    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]
    base = f"/api/v1/document-revisions/{revision_id}"
    upload = start_upload(client, scoped["alice"], revision_id).json()
    scan(client, upload, "CLEAN", document_id, revision_id)
    client.post(f"{base}/checkout", headers=scoped["alice"])

    review = client.post(
        f"{base}/transitions",
        headers={**admin_headers, "If-Match": '"1"'},  # 잠금은 ETag를 바꾸지 않는다
        json={"target_state": "Review", "reason": "ready for review"},
    )

    assert review.status_code == 200, review.text
    assert client.get(f"{base}/checkout", headers=scoped["bob"]).json()["checked_out_by"] is None
    not_inwork = client.post(f"{base}/checkout", headers=scoped["alice"])
    assert not_inwork.status_code == 409
    assert not_inwork.json()["code"] == "CHECKOUT_NOT_ALLOWED"


def test_download_content_type_comes_from_extension_not_declared_value(client, scoped, storage):
    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]
    upload = start_upload(
        client, scoped["alice"], revision_id, "spec.pdf", "application/octet-stream"
    ).json()
    version = scan(client, upload, "CLEAN", document_id, revision_id).json()["file_version"]
    storage.objects[version["object_key"]] = b"<html>"

    response = client.get(f"/api/v1/file-versions/{version['id']}/content", headers=scoped["bob"])

    assert response.headers["content-type"].startswith("application/pdf")


def test_failed_uploads_are_not_pushed_out_by_newer_sessions(client, scoped):
    revision_id = scoped["revision"]["id"]
    document_id = scoped["document"]["id"]
    infected = start_upload(client, scoped["alice"], revision_id).json()
    scan(client, infected, "INFECTED", document_id, revision_id)
    with SessionLocal() as db:
        for index in range(60):  # limit보다 많은 최근 진행 중 세션
            db.add(
                FileUploadSession(
                    document_revision_id=revision_id,
                    file_name=f"new-{index}.step",
                    object_key=f"quarantine/new-{index}",
                    expected_sha256="b" * 64,
                    expected_size_bytes=4,
                    content_type="model/step",
                    status="AWAITING_UPLOAD",
                    expires_at=utc_now() + timedelta(minutes=10),
                    created_by="alice",
                )
            )
        db.commit()

    failed = client.get(
        f"/api/v1/document-revisions/{revision_id}/upload-sessions/failed", headers=scoped["alice"]
    ).json()

    assert [item["id"] for item in failed] == [infected["id"]]


def test_lock_taken_after_session_creation_blocks_finalize(client, scoped):
    document_id, revision_id = scoped["document"]["id"], scoped["revision"]["id"]
    upload = start_upload(client, scoped["bob"], revision_id).json()
    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

    response = scan(client, upload, "CLEAN", document_id, revision_id)

    assert response.status_code == 409
    assert response.json()["code"] == "DOCUMENT_CHECKED_OUT"
    files = client.get(f"/api/v1/document-revisions/{revision_id}/files", headers=scoped["alice"])
    assert files.json() == []
    with SessionLocal() as db:
        assert db.get(FileUploadSession, upload["id"]).status == "ERROR"


def test_repeat_checkout_by_holder_does_not_extend_expiry(client, scoped):
    revision_id = scoped["revision"]["id"]
    path = f"/api/v1/document-revisions/{revision_id}/checkout"
    first = client.post(path, headers=scoped["alice"]).json()["expires_at"]

    second = client.post(path, headers=scoped["alice"])

    assert second.status_code == 200
    assert second.json()["expires_at"].rstrip("Z") == first.rstrip("Z")  # SQLite는 tz를 잃는다
    with SessionLocal() as db:
        actions = db.scalars(
            select(AuditEvent.action).where(AuditEvent.action == "document_revision.checked_out")
        ).all()
        assert len(actions) == 1


def test_force_release_respects_document_scope(client, scoped, admin_headers):
    revision_id = scoped["revision"]["id"]
    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

    response = client.post(
        f"/api/v1/document-revisions/{revision_id}/checkout/force-release",
        headers=admin_headers,
        json={"reason": "admin override"},
    )

    assert response.status_code == 200


def test_scanner_waits_while_another_user_holds_the_lock_then_completes(client, scoped):
    import hashlib

    from axplm.file_scanner import ScanObservation, process_once

    content = b"data"
    digest = hashlib.sha256(content).hexdigest()
    revision_id = scoped["revision"]["id"]
    upload = client.post(
        f"/api/v1/document-revisions/{revision_id}/upload-sessions",
        headers=scoped["bob"],
        json={
            "file_name": "part.step",
            "expected_sha256": digest,
            "expected_size_bytes": len(content),
            "content_type": "model/step",
        },
    ).json()
    client.post(f"/api/v1/document-revisions/{revision_id}/checkout", headers=scoped["alice"])

    class Storage(MemoryStorage):
        def __init__(self):
            super().__init__()
            self.objects = {upload["object_key"]: content}
            self.copies = []

        def copy_object(self, source_key, destination_key):
            self.copies.append((source_key, destination_key))

        def remove_object(self, object_key):
            self.objects.pop(object_key)

    class Scanner:
        def scan(self, chunks):
            return ScanObservation("CLEAN", digest, len(content))

    storage = Storage()
    assert process_once(storage, Scanner()) == (0, 0)
    assert storage.copies == []  # 승격 복사 없음
    assert upload["object_key"] in storage.objects  # 일시 잠금이므로 원본 유지
    client.post(f"/api/v1/document-revisions/{revision_id}/checkin", headers=scoped["alice"])
    assert process_once(storage, Scanner()) == (1, 0)  # 잠금 해제 뒤 재시도로 완료
    assert len(storage.copies) == 1
    with SessionLocal() as db:
        assert db.get(FileUploadSession, upload["id"]).status == "CLEAN"
