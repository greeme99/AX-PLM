import copy

import pytest
from sqlalchemy import select
from test_redline import add_line, make_part, release

from axplm import integration_adapter
from axplm.database import SessionLocal
from axplm.models import AuditEvent, BomBaseline, IntegrationDelivery, OutboxEvent, PartRevision


def released_event(client, headers):
    """업무 API로 ECO를 릴리스해 만든 Outbox 릴리스 이벤트(CloudEvent)를 돌려준다."""
    _, child = make_part(client, headers, "INT-CHILD")
    _, asm = make_part(client, headers, "INT-ASM")
    add_line(client, headers, asm, child, "0010")
    release(client, headers, asm, "ECO-INT-1")
    with SessionLocal() as db:
        outbox = db.scalar(
            select(OutboxEvent).where(OutboxEvent.event_type == integration_adapter.RELEASE_EVENT)
        )
        return dict(outbox.payload), asm["id"]


def reconciliation(client, headers):
    response = client.get("/api/v1/integrations/reconciliation", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_release_is_applied_to_both_targets_with_projection(client, admin_headers):
    event, _ = released_event(client, admin_headers)

    assert integration_adapter.apply_release(event) == 2
    assert integration_adapter.apply_release(event) == 0  # 멱등

    result = reconciliation(client, admin_headers)
    assert result["event_count"] == 1  # Outbox 행이 별도 미수신 이벤트로 중복 집계되지 않는다
    assert result["reconciled_count"] == 1
    assert result["failed_count"] == 0
    assert result["mismatch_count"] == 0
    item = result["items"][0]
    assert item["targets"] == {"ERP": "APPLIED", "MES": "APPLIED"}
    assert item["target_details"]["ERP"]["attempts"] == 1


def test_projection_failure_is_recorded_per_target_and_retried(client, admin_headers, monkeypatch):
    event, _ = released_event(client, admin_headers)
    monkeypatch.setattr(
        integration_adapter,
        "build_projection",
        lambda db, payload: (_ for _ in ()).throw(ConnectionError("secret-host:5432 refused")),
    )

    with pytest.raises(RuntimeError):
        integration_adapter.apply_release(event)

    result = reconciliation(client, admin_headers)
    item = result["items"][0]
    assert item["targets"] == {"ERP": "FAILED", "MES": "FAILED"}
    assert (
        item["target_details"]["ERP"]["last_error"] == "ConnectionError"
    )  # 원인 전문은 저장 안 함
    assert "secret-host" not in str(result)
    assert result["failed_count"] == 2
    assert result["reconciled_count"] == 0

    monkeypatch.undo()
    assert integration_adapter.apply_release(event) == 2  # 재전달 시 FAILED를 다시 적용
    again = reconciliation(client, admin_headers)
    assert again["failed_count"] == 0
    assert again["items"][0]["target_details"]["ERP"]["attempts"] == 2


def test_db_error_during_projection_still_records_failed(client, admin_headers, monkeypatch):
    event, _ = released_event(client, admin_headers)

    def broken(db, payload):  # flush 단계 IntegrityError로 세션을 rollback 필요 상태로 만든다.
        db.add(
            IntegrationDelivery(
                event_id=event["id"],
                event_type=integration_adapter.RELEASE_EVENT,
                target_system="ERP",
                payload_hash="x",
                payload={},
            )
        )
        db.flush()

    monkeypatch.setattr(integration_adapter, "build_projection", broken)
    with pytest.raises(RuntimeError):
        integration_adapter.apply_release(event)

    item = reconciliation(client, admin_headers)["items"][0]
    assert item["targets"] == {"ERP": "FAILED", "MES": "FAILED"}
    assert item["target_details"]["ERP"]["last_error"] == "IntegrityError"


def test_mismatches_are_reported_per_field(client, admin_headers):
    event, revision_id = released_event(client, admin_headers)
    integration_adapter.apply_release(event)
    with SessionLocal() as db:
        delivery = db.scalar(
            select(IntegrationDelivery).where(IntegrationDelivery.target_system == "MES")
        )
        projection = copy.deepcopy(delivery.projection)
        baseline_id = next(iter(projection["baselines"]))
        projection["baselines"][baseline_id]["checksum"] = "tampered"
        projection["revisions"][revision_id]["part_number"] = "OTHER"
        projection["baselines"][baseline_id]["lines"]["0010"]["quantity"] = "99"
        delivery.projection = projection
        db.commit()

    result = reconciliation(client, admin_headers)
    found = {m["path"]: m for m in result["items"][0]["mismatches"]["MES"]}

    assert result["mismatch_count"] == 3
    assert result["items"][0]["mismatches"]["ERP"] == []
    assert result["items"][0]["reconciled"] is False
    assert found[f"baselines.{baseline_id}.checksum"]["expected"] == "tampered"
    assert found[f"revisions.{revision_id}.part_number"]["expected"] == "OTHER"
    assert found[f"baselines.{baseline_id}.lines.0010.quantity"]["expected"] == "99"


def test_superseded_state_is_not_a_mismatch_but_other_states_are(client, admin_headers):
    event, revision_id = released_event(client, admin_headers)
    integration_adapter.apply_release(event)

    with SessionLocal() as db:
        db.get(PartRevision, revision_id).state = "Superseded"
        db.commit()
    assert reconciliation(client, admin_headers)["mismatch_count"] == 0

    with SessionLocal() as db:
        db.get(PartRevision, revision_id).state = "Draft"
        db.commit()
    result = reconciliation(client, admin_headers)
    assert [m["path"] for m in result["items"][0]["mismatches"]["ERP"]] == [
        f"revisions.{revision_id}.state"
    ]


def test_legacy_delivery_without_projection_is_unverified_not_mismatched(client, admin_headers):
    event, _ = released_event(client, admin_headers)
    integration_adapter.apply_release(event)
    with SessionLocal() as db:
        for delivery in db.scalars(select(IntegrationDelivery)):
            delivery.projection = None
        db.commit()

    result = reconciliation(client, admin_headers)

    assert result["mismatch_count"] == 0
    assert result["items"][0]["mismatches"] == {"ERP": None, "MES": None}
    assert result["items"][0]["reconciled"] is False  # 검증 전이라 완료로 세지 않음
    assert result["reconciled_count"] == 0


def test_manual_reprocess_resyncs_target_audits_and_is_admin_only(client, admin_headers):
    event, _ = released_event(client, admin_headers)
    integration_adapter.apply_release(event)
    with SessionLocal() as db:
        delivery = db.scalar(
            select(IntegrationDelivery).where(IntegrationDelivery.target_system == "ERP")
        )
        delivery.status = "FAILED"
        delivery.last_error = "TimeoutError"
        projection = copy.deepcopy(delivery.projection)
        baseline_id = next(iter(projection["baselines"]))
        projection["baselines"][baseline_id]["checksum"] = "stale"
        delivery.projection = projection
        db.commit()
    path = f"/api/v1/integrations/deliveries/{event['id']}/reprocess"

    denied = client.post(
        path,
        headers={"X-User-ID": "auditor", "X-Roles": "auditor"},
        json={"target_system": "ERP"},
    )
    assert denied.status_code == 403
    invalid = client.post(path, headers=admin_headers, json={"target_system": "SAP"})
    assert invalid.status_code == 422
    unknown = client.post(
        "/api/v1/integrations/deliveries/nope/reprocess",
        headers=admin_headers,
        json={"target_system": "ERP"},
    )
    assert unknown.status_code == 404

    first = client.post(path, headers=admin_headers, json={"target_system": "ERP"})
    second = client.post(path, headers=admin_headers, json={"target_system": "ERP"})

    assert first.status_code == 200, first.text
    assert first.json()["status"] == "APPLIED"
    assert second.json()["status"] == "APPLIED"
    result = reconciliation(client, admin_headers)
    assert result["failed_count"] == 0
    assert result["mismatch_count"] == 0
    assert result["items"][0]["reconciled"] is True
    with SessionLocal() as db:
        actions = db.scalars(
            select(AuditEvent.action).where(AuditEvent.action == "integration.reprocessed")
        ).all()
        assert len(actions) == 2
        first_audit = db.scalar(
            select(AuditEvent)
            .where(AuditEvent.action == "integration.reprocessed")
            .order_by(AuditEvent.created_at)
        )
        assert first_audit.before["status"] == "FAILED"
        assert first_audit.before["mismatch_paths"] == [f"baselines.{baseline_id}.checksum"]
        assert db.scalar(select(BomBaseline.id)) is not None


def test_auditor_reads_company_wide_reconciliation_and_limit_bounds_window(client, admin_headers):
    event, _ = released_event(client, admin_headers)
    integration_adapter.apply_release(event)
    auditor = {"X-User-ID": "aud", "X-Roles": "auditor", "X-Site-IDs": "SOME-OTHER-SITE"}

    assert reconciliation(client, auditor)["event_count"] == 1  # 사업장과 무관하게 전사 조회
    designer = {"X-User-ID": "d", "X-Roles": "designer"}
    assert client.get("/api/v1/integrations/reconciliation", headers=designer).status_code == 403
    bad = client.get("/api/v1/integrations/reconciliation?limit=0", headers=auditor)
    assert bad.status_code == 422
