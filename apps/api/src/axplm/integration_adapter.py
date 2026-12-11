from __future__ import annotations

import asyncio
import hashlib
import json
import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import get_settings
from .database import SessionLocal
from .errors import DomainError
from .models import BomBaseline, IntegrationDelivery, OutboxEvent, PartRevision
from .nats_retry import retry_or_terminate
from .services import add_audit

logger = logging.getLogger(__name__)
RELEASE_EVENT = "com.axplm.product.released.v1"


TARGETS = ("ERP", "MES")
LIVE_STATES = ("Released", "Superseded")


def payload_digest(payload: dict) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_release(event: dict) -> dict:
    if event.get("type") != RELEASE_EVENT or not isinstance(event.get("data"), dict):
        raise ValueError("Unsupported product release event")
    payload = event["data"]
    if (
        not payload.get("eco_id")
        or not payload.get("revision_ids")
        or not payload.get("baseline_ids")
    ):
        raise ValueError("Product release event is missing required identifiers")
    return payload


def build_projection(db: Session, payload: dict) -> dict:
    """payload의 ID를 PLM 원본에서 풀어 대사 대상 업무 필드를 만든다."""
    revisions: dict = {}
    for revision_id in sorted(payload["revision_ids"]):
        revision = db.get(PartRevision, revision_id)
        revisions[revision_id] = (
            None
            if revision is None
            else {
                "part_number": revision.part_master.part_number,
                "revision": revision.revision,
                "state": revision.state,
            }
        )
    baselines: dict = {}
    for baseline_id in sorted(payload["baseline_ids"]):
        baseline = db.get(BomBaseline, baseline_id)
        baselines[baseline_id] = (
            None
            if baseline is None
            else {
                "checksum": baseline.checksum,
                "released_at": baseline.created_at.isoformat(),
                "lines": {
                    line.find_number: {"quantity": str(line.quantity), "unit": line.unit}
                    for line in baseline.lines
                },
            }
        )
    return {"revisions": revisions, "baselines": baselines}


def _diff(expected, actual, path: str = ""):
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in sorted(expected.keys() | actual.keys()):
            yield from _diff(expected.get(key), actual.get(key), f"{path}.{key}" if path else key)
    elif expected != actual:
        yield {"path": path, "expected": expected, "actual": actual}


def find_mismatches(
    db: Session, delivery: IntegrationDelivery, cache: dict | None = None
) -> list[dict] | None:
    """보관된 projection과 현재 PLM 원본의 차이. projection이 없으면 None(미기록).

    cache: 같은 payload(ERP·MES 쌍)는 현재 projection을 한 번만 만든다.
    """
    if delivery.projection is None:
        return None
    if cache is None:
        current = build_projection(db, delivery.payload)
    else:
        if delivery.payload_hash not in cache:
            cache[delivery.payload_hash] = build_projection(db, delivery.payload)
        current = cache[delivery.payload_hash]
    return [
        item
        for item in _diff(delivery.projection, current)
        # 이후 다른 ECO로 Superseded 되는 것은 정상 경로다.
        if not (
            item["path"].endswith(".state")
            and item["expected"] in LIVE_STATES
            and item["actual"] in LIVE_STATES
        )
    ]


def _new_delivery(db: Session, event_id: str, target: str, payload: dict) -> IntegrationDelivery:
    delivery = IntegrationDelivery(
        event_id=event_id,
        event_type=RELEASE_EVENT,
        target_system=target,
        payload_hash=payload_digest(payload),
        payload=payload,
        attempts=0,
    )
    db.add(delivery)
    return delivery


def _find_delivery(db: Session, event_id: str, target: str) -> IntegrationDelivery | None:
    return db.scalar(
        select(IntegrationDelivery).where(
            IntegrationDelivery.event_id == event_id,
            IntegrationDelivery.target_system == target,
        )
    )


def apply_release(event: dict) -> int:
    payload = validate_release(event)
    created = failures = 0
    with SessionLocal() as db:
        for target in TARGETS:
            delivery = _find_delivery(db, event["id"], target)
            # APPLIED는 멱등 건너뜀. FAILED·REJECTED(현재 생성 경로 없음)는 재전달 시 재적용.
            if delivery is not None and delivery.status == "APPLIED":
                continue
            if delivery is None:
                delivery = _new_delivery(db, event["id"], target, payload)
            delivery.attempts += 1
            try:
                delivery.projection = build_projection(db, payload)
                delivery.status = "APPLIED"
                delivery.last_error = None
            except Exception as exc:  # 원인 전문은 로그에만 남기고 기록에는 유형만 보관한다.
                logger.exception("release projection build failed", extra={"target": target})
                failures += 1
                db.rollback()  # DB 오류 뒤에도 세션을 복구해 FAILED를 기록할 수 있게 한다.
                delivery = _find_delivery(db, event["id"], target) or _new_delivery(
                    db, event["id"], target, payload
                )
                delivery.attempts += 1
                delivery.status = "FAILED"
                delivery.last_error = type(exc).__name__
            try:
                db.commit()
                created += delivery.status == "APPLIED"
            except IntegrityError:
                db.rollback()
    if failures:
        raise RuntimeError("release projection failed")
    return created


def reprocess_delivery(db: Session, event_id: str, target: str, *, actor: str, correlation_id: str):
    """수동 재처리: Outbox 원본 payload로 대상 기록을 다시 만들어 적용한다."""
    if target not in TARGETS:
        raise DomainError("INVALID_TARGET", "Target system must be ERP or MES", status_code=422)
    source = db.scalar(
        select(OutboxEvent)
        .where(OutboxEvent.aggregate_id == event_id, OutboxEvent.event_type == RELEASE_EVENT)
        .order_by(OutboxEvent.created_at.desc())
        .limit(1)
    )
    if source is None:
        raise DomainError("EVENT_NOT_FOUND", "Release event was not found", status_code=404)
    payload = validate_release(source.payload)
    delivery = _find_delivery(db, event_id, target)
    # 재처리는 기존 기록을 덮어쓰므로, 무엇을 덮었는지 감사 before에 남긴다(값이 아닌 경로만).
    before = (
        None
        if delivery is None
        else {
            "status": delivery.status,
            "attempts": delivery.attempts,
            "payload_hash": delivery.payload_hash,
            "mismatch_paths": [m["path"] for m in find_mismatches(db, delivery) or []],
        }
    )
    if delivery is None:
        delivery = _new_delivery(db, event_id, target, payload)
    delivery.payload = payload
    delivery.payload_hash = payload_digest(payload)
    delivery.projection = build_projection(db, payload)
    delivery.status = "APPLIED"
    delivery.attempts += 1
    delivery.last_error = None
    add_audit(
        db,
        actor=actor,
        action="integration.reprocessed",
        entity_type="IntegrationDelivery",
        entity_id=event_id,
        correlation_id=correlation_id,
        before=before,
        after={"target_system": target, "status": "APPLIED", "attempts": delivery.attempts},
        reason=f"Manual reprocess of {target} delivery",
    )
    db.commit()
    return delivery


def build_reconciliation(db: Session, limit: int = 200) -> dict:
    # ponytail: 최근 limit개 이벤트만 대사한다(건수는 이 창 기준). 페이지 처리로 확장 가능.
    release_events = db.scalars(
        select(OutboxEvent)
        .where(OutboxEvent.event_type == RELEASE_EVENT)
        .order_by(OutboxEvent.created_at.desc())
        .limit(limit)
    ).all()
    deliveries = db.scalars(
        select(IntegrationDelivery)
        .where(IntegrationDelivery.event_id.in_([e.aggregate_id for e in release_events]))
        .order_by(IntegrationDelivery.received_at.desc())
    ).all()
    projection_cache: dict = {}
    items: dict[str, dict] = {}

    def row_for(event_id: str, event_type: str, payload_hash: str | None, received_at):
        return items.setdefault(
            event_id,
            {
                "event_id": event_id,
                "event_type": event_type,
                "payload_hash": payload_hash,
                "targets": {},
                "target_details": {},
                "mismatches": {},
                "received_at": received_at,
            },
        )

    for delivery in deliveries:
        item = row_for(
            delivery.event_id, delivery.event_type, delivery.payload_hash, delivery.received_at
        )
        item["targets"][delivery.target_system] = delivery.status
        item["target_details"][delivery.target_system] = {
            "attempts": delivery.attempts,
            "last_error": delivery.last_error,
            "updated_at": delivery.updated_at,
        }
        item["mismatches"][delivery.target_system] = find_mismatches(
            db, delivery, projection_cache
        )
    for event in release_events:
        # CloudEvent id는 ECO id이고 Outbox 행 id와 다르므로 aggregate_id로 맞춘다.
        row_for(event.aggregate_id, event.event_type, None, event.created_at)
    rows = list(items.values())
    for item in rows:
        # projection이 없는 0012 이전 기록(None)은 검증 전이므로 완료로 세지 않는다.
        item["reconciled"] = all(
            item["targets"].get(target) == "APPLIED" and item["mismatches"].get(target) == []
            for target in TARGETS
        )
    return {
        "delivery_count": len(deliveries),
        "event_count": len(rows),
        "reconciled_count": sum(1 for item in rows if item["reconciled"]),
        "pending_count": sum(1 for item in rows if not item["reconciled"]),
        "failed_count": sum(1 for row in deliveries if row.status == "FAILED"),
        "mismatch_count": sum(
            len(found or []) for item in rows for found in item["mismatches"].values()
        ),
        "items": rows,
    }


async def consume_forever() -> None:
    import nats
    from nats.errors import TimeoutError as NatsTimeoutError
    from nats.js.errors import NotFoundError

    client = await nats.connect(get_settings().nats_url, name="axplm-mock-integration-adapter")
    jetstream = client.jetstream()
    try:
        try:
            await jetstream.stream_info("AXPLM_EVENTS")
        except NotFoundError:
            await jetstream.add_stream(
                name="AXPLM_EVENTS", subjects=["com.axplm.>"], storage="file"
            )
        subscription = await jetstream.pull_subscribe(
            RELEASE_EVENT,
            durable="axplm-mock-erp-mes-v1",
            stream="AXPLM_EVENTS",
        )
        while True:
            try:
                messages = await subscription.fetch(batch=20, timeout=2)
            except NatsTimeoutError:
                continue
            for message in messages:
                try:
                    created = await asyncio.to_thread(apply_release, json.loads(message.data))
                    await message.ack()
                    logger.info("release projection applied", extra={"deliveries_created": created})
                except Exception:
                    logger.exception("release projection failed")
                    await retry_or_terminate(message)
    finally:
        await client.drain()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(consume_forever())
