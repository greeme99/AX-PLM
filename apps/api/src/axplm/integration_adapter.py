from __future__ import annotations

import asyncio
import hashlib
import json
import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .config import get_settings
from .database import SessionLocal
from .models import IntegrationDelivery

logger = logging.getLogger(__name__)
RELEASE_EVENT = "com.axplm.product.released.v1"


def apply_release(event: dict) -> int:
    if event.get("type") != RELEASE_EVENT or not isinstance(event.get("data"), dict):
        raise ValueError("Unsupported product release event")
    payload = event["data"]
    if (
        not payload.get("eco_id")
        or not payload.get("revision_ids")
        or not payload.get("baseline_ids")
    ):
        raise ValueError("Product release event is missing required identifiers")
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    created = 0
    with SessionLocal() as db:
        for target in ("ERP", "MES"):
            exists = db.scalar(
                select(IntegrationDelivery.id).where(
                    IntegrationDelivery.event_id == event["id"],
                    IntegrationDelivery.target_system == target,
                )
            )
            if exists:
                continue
            db.add(
                IntegrationDelivery(
                    event_id=event["id"],
                    event_type=event["type"],
                    target_system=target,
                    status="APPLIED",
                    payload_hash=digest,
                    payload=payload,
                )
            )
            try:
                db.commit()
                created += 1
            except IntegrityError:
                db.rollback()
    return created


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
                    await message.nak()
    finally:
        await client.drain()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(consume_forever())
