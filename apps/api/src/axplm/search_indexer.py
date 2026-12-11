from __future__ import annotations

import argparse
import asyncio
import json
import logging

from sqlalchemy import select

from .config import get_settings
from .database import SessionLocal
from .models import Document, PartMaster
from .nats_retry import retry_or_terminate
from .search import OpenSearchBackend, SearchUnavailable

logger = logging.getLogger(__name__)
INDEX_STARTUP_ATTEMPTS = 12
INDEX_STARTUP_DELAY_SECONDS = 5


def part_record(part: PartMaster) -> dict:
    return {
        "object_type": "PartMaster",
        "object_id": part.id,
        "number": part.part_number,
        "title": part.name,
        "classification": part.classification,
        "site_id": part.site_id,
        "project_id": part.project_id,
        "content": "",
        "updated_at": part.created_at.isoformat(),
    }


def document_record(document: Document) -> dict:
    return {
        "object_type": "Document",
        "object_id": document.id,
        "number": document.document_number,
        "title": document.title,
        "classification": document.classification,
        "site_id": document.site_id,
        "project_id": document.project_id,
        "content": "",
        "updated_at": document.created_at.isoformat(),
    }


def reindex_all(backend: OpenSearchBackend) -> int:
    backend.ensure_index()
    indexed = 0
    with SessionLocal() as db:
        for part in db.scalars(select(PartMaster).order_by(PartMaster.id)):
            backend.index_record(part_record(part))
            indexed += 1
        for document in db.scalars(select(Document).order_by(Document.id)):
            backend.index_record(document_record(document))
            indexed += 1
    return indexed


async def consume_forever(backend: OpenSearchBackend) -> None:
    import nats
    from nats.errors import TimeoutError as NatsTimeoutError
    from nats.js.errors import NotFoundError

    settings = get_settings()
    await ensure_index_available(backend)
    client = await nats.connect(settings.nats_url, name="axplm-search-indexer")
    jetstream = client.jetstream()
    try:
        await jetstream.stream_info("AXPLM_EVENTS")
    except NotFoundError:
        await jetstream.add_stream(name="AXPLM_EVENTS", subjects=["com.axplm.>"], storage="file")
    subscription = await jetstream.pull_subscribe(
        "com.axplm.search.record.upsert.v1",
        durable="axplm-search-indexer-v1",
        stream="AXPLM_EVENTS",
    )
    try:
        while True:
            try:
                messages = await subscription.fetch(batch=50, timeout=2)
            except NatsTimeoutError:
                continue
            for message in messages:
                try:
                    event = json.loads(message.data)
                    await asyncio.to_thread(backend.index_record, event["data"])
                    await message.ack()
                except Exception:
                    logger.exception("search indexing failed")
                    await retry_or_terminate(message)
    finally:
        await client.drain()


async def ensure_index_available(
    backend: OpenSearchBackend,
    *,
    attempts: int = INDEX_STARTUP_ATTEMPTS,
    delay: float = INDEX_STARTUP_DELAY_SECONDS,
) -> None:
    for attempt in range(1, attempts + 1):
        try:
            await asyncio.to_thread(backend.ensure_index)
            return
        except SearchUnavailable:
            if attempt == attempts:
                raise
            logger.warning("OpenSearch index is not ready; retrying (%s/%s)", attempt, attempts)
            await asyncio.sleep(delay)


def main() -> int:
    parser = argparse.ArgumentParser(description="AX-PLM OpenSearch projection worker")
    parser.add_argument("--reindex", action="store_true", help="rebuild all current records")
    args = parser.parse_args()
    backend = OpenSearchBackend()
    if args.reindex:
        print(f"indexed records: {reindex_all(backend)}")
        return 0
    asyncio.run(consume_forever(backend))
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
