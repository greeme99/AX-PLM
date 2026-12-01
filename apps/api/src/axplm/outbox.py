from __future__ import annotations

import asyncio
import json
import logging
from datetime import timedelta
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, sessionmaker

from .config import get_settings
from .database import SessionLocal
from .models import OutboxEvent, utc_now

logger = logging.getLogger(__name__)


class EventPublisher(Protocol):
    async def publish(self, subject: str, payload: dict, message_id: str) -> None: ...


class NatsJetStreamPublisher:
    def __init__(self, url: str) -> None:
        self.url = url
        self._client = None
        self._jetstream = None

    async def connect(self) -> None:
        import nats
        from nats.js.errors import NotFoundError

        self._client = await nats.connect(self.url, name="axplm-outbox")
        self._jetstream = self._client.jetstream()
        try:
            await self._jetstream.stream_info("AXPLM_EVENTS")
        except NotFoundError:
            await self._jetstream.add_stream(
                name="AXPLM_EVENTS",
                subjects=["com.axplm.>"],
                storage="file",
            )

    async def publish(self, subject: str, payload: dict, message_id: str) -> None:
        if self._jetstream is None:
            await self.connect()
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        await self._jetstream.publish(
            subject,
            encoded,
            headers={"Nats-Msg-Id": message_id, "Content-Type": "application/cloudevents+json"},
        )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.drain()


def _eligible_events(db: Session, limit: int) -> list[OutboxEvent]:
    now = utc_now()
    statement = (
        select(OutboxEvent)
        .where(
            OutboxEvent.published_at.is_(None),
            OutboxEvent.dead_lettered_at.is_(None),
            or_(OutboxEvent.next_attempt_at.is_(None), OutboxEvent.next_attempt_at <= now),
        )
        .order_by(OutboxEvent.created_at)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    return list(db.scalars(statement).all())


async def dispatch_once(
    publisher: EventPublisher,
    *,
    session_factory: sessionmaker = SessionLocal,
    batch_size: int = 100,
    max_attempts: int = 8,
) -> tuple[int, int]:
    published = 0
    failed = 0
    with session_factory() as db:
        events = _eligible_events(db, batch_size)
        for event in events:
            try:
                await publisher.publish(event.event_type, event.payload, event.id)
                event.published_at = utc_now()
                event.last_error = None
                event.next_attempt_at = None
                published += 1
            except Exception as exc:  # worker boundary: record and continue
                failed += 1
                event.attempt_count += 1
                event.last_error = f"{type(exc).__name__}: {exc}"[:2000]
                if event.attempt_count >= max_attempts:
                    event.dead_lettered_at = utc_now()
                    event.next_attempt_at = None
                else:
                    delay_seconds = min(300, 2**event.attempt_count)
                    event.next_attempt_at = utc_now() + timedelta(seconds=delay_seconds)
            db.commit()
    return published, failed


async def run_forever(poll_interval_seconds: float = 1.0) -> None:
    settings = get_settings()
    publisher = NatsJetStreamPublisher(settings.nats_url)
    try:
        while True:
            published, failed = await dispatch_once(publisher)
            if published or failed:
                logger.info(
                    "outbox batch complete", extra={"published": published, "failed": failed}
                )
            await asyncio.sleep(poll_interval_seconds)
    finally:
        await publisher.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_forever())
