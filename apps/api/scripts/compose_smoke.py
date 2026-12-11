"""Run against the isolated development Compose stack from the API container."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time
import uuid
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

import nats
import psycopg

from axplm.file_scanner import ClamAvMalwareScanner
from axplm.storage import MinioObjectStorage

API_BASE = "http://api:8000"
HEADERS = {"X-User-ID": "compose-smoke", "X-Roles": "admin"}
CHECKS: list[str] = []


def record(name: str) -> None:
    CHECKS.append(name)
    print(f"PASS {name}", flush=True)


def request_json(url: str, *, method: str = "GET", body: dict | None = None) -> dict | list:
    data = json.dumps(body).encode() if body is not None else None
    headers = {**HEADERS, "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"{method} {url}: {exc.code} {exc.read().decode()}") from exc


def api(path: str, *, method: str = "GET", body: dict | None = None) -> dict | list:
    return request_json(API_BASE + path, method=method, body=body)


def wait_for(name: str, predicate, timeout: int = 90):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            result = predicate()
            if result:
                record(name)
                return result
        except Exception as exc:
            last_error = exc
        time.sleep(2)
    raise RuntimeError(f"{name} timed out: {last_error}")


def database_url() -> str:
    return os.environ["AXPLM_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://", 1)


def check_database() -> None:
    with psycopg.connect(database_url()) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM schema_migrations")
        assert cursor.fetchone()[0] == 13, "Expected migrations 0001–0013"
        cursor.execute("SELECT to_regclass('public.saved_searches')")
        assert cursor.fetchone()[0] == "saved_searches"
        cursor.execute("SELECT to_regclass('public.integration_deliveries')")
        assert cursor.fetchone()[0] == "integration_deliveries"
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'bom_baseline_lines'
              AND column_name IN (
                'reference_designators', 'effective_from', 'effective_to', 'spec_recorded'
              )
            """
        )
        assert {row[0] for row in cursor.fetchall()} == {
            "reference_designators",
            "effective_from",
            "effective_to",
            "spec_recorded",
        }
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'integration_deliveries'
              AND column_name IN ('projection', 'attempts', 'last_error', 'updated_at')
            """
        )
        assert {row[0] for row in cursor.fetchall()} == {
            "projection",
            "attempts",
            "last_error",
            "updated_at",
        }
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'document_revisions'
              AND column_name IN ('checked_out_by', 'checked_out_at', 'checkout_expires_at')
            """
        )
        assert {row[0] for row in cursor.fetchall()} == {
            "checked_out_by",
            "checked_out_at",
            "checkout_expires_at",
        }
    record("PostgreSQL migrations 0001–0013")


def check_keycloak() -> None:
    metadata = wait_for(
        "Keycloak realm discovery",
        lambda: request_json("http://keycloak:8080/realms/axplm/.well-known/openid-configuration"),
        timeout=120,
    )
    assert metadata["issuer"].endswith("/realms/axplm")
    assert metadata["jwks_uri"]
    jwks = wait_for("Keycloak JWKS reachable", lambda: request_json(metadata["jwks_uri"]))
    assert jwks["keys"], "Keycloak has no signing key"


def check_opensearch() -> None:
    health = wait_for(
        "OpenSearch cluster response",
        lambda: request_json("http://opensearch:9200/_cluster/health"),
        timeout=120,
    )
    assert health["status"] in {"green", "yellow"}
    record("OpenSearch cluster health")


async def check_nats() -> None:
    client = await nats.connect(os.environ.get("AXPLM_NATS_URL", "nats://nats:4222"))
    try:
        stream = await client.jetstream().stream_info("AXPLM_EVENTS")
        assert stream.config.name == "AXPLM_EVENTS"
        assert stream.state.messages > 0
    finally:
        await client.drain()
    record("NATS JetStream received Outbox event")


def check_outbox_published(part_id: str) -> bool:
    with psycopg.connect(database_url()) as connection, connection.cursor() as cursor:
        cursor.execute(
            "SELECT published_at, last_error FROM outbox_events "
            "WHERE aggregate_id = %s AND event_type = %s",
            (part_id, "com.axplm.search.record.upsert.v1"),
        )
        rows = cursor.fetchall()
        return bool(rows) and all(published is not None and not error for published, error in rows)


def check_search_projection(part_number: str, part_id: str) -> None:
    def indexed() -> bool:
        result = api(f"/api/v1/search?q={quote(part_number)}&limit=20")
        return result["mode"] == "opensearch" and any(
            item["id"] == part_id for item in result["items"]
        )

    wait_for("Outbox published to NATS", lambda: check_outbox_published(part_id))
    wait_for("OpenSearch projection visible through API", indexed)
    asyncio.run(check_nats())


def check_file_pipeline(suffix: str) -> None:
    storage = MinioObjectStorage()
    wait_for("MinIO bucket ready", lambda: storage.client.bucket_exists(storage.bucket))
    document = api(
        "/api/v1/documents",
        method="POST",
        body={
            "document_number": f"SMOKE-DOC-{suffix}",
            "title": "Compose smoke document",
            "classification": "TEST",
        },
    )
    revision = api(
        f"/api/v1/documents/{document['id']}/revisions",
        method="POST",
        body={"revision": "A"},
    )
    content = b"AX-PLM Compose integration clean file\n"
    digest = hashlib.sha256(content).hexdigest()
    session = api(
        f"/api/v1/document-revisions/{revision['id']}/upload-sessions",
        method="POST",
        body={
            "file_name": "compose-smoke.txt",
            "expected_sha256": digest,
            "expected_size_bytes": len(content),
            "content_type": "text/plain",
        },
    )
    upload = Request(
        session["upload_url"], data=content, method="PUT", headers={"Content-Type": "text/plain"}
    )
    with urlopen(upload, timeout=20) as response:
        assert response.status == 200
    record("MinIO presigned upload")

    def clean_file():
        files = api(f"/api/v1/document-revisions/{revision['id']}/files")
        return next(
            (item for item in files if item["sha256"] == digest and item["scan_status"] == "CLEAN"),
            None,
        )

    file_version = wait_for("ClamAV clean scan and file promotion", clean_file, timeout=180)
    response = storage.client.get_object(storage.bucket, file_version["object_key"])
    try:
        assert response.read() == content
    finally:
        response.close()
        response.release_conn()
    record("MinIO promoted file checksum")


def main() -> None:
    suffix = uuid.uuid4().hex[:10].upper()
    wait_for("API health", lambda: api("/health")["status"] == "ok", timeout=120)
    check_database()
    check_keycloak()
    check_opensearch()
    part_number = f"SMOKE-PART-{suffix}"
    part = api(
        "/api/v1/parts",
        method="POST",
        body={
            "part_number": part_number,
            "name": "Compose indexed part",
            "classification": "ELECTRONIC",
        },
    )
    check_search_projection(part_number, part["id"])
    wait_for(
        "ClamAV direct clean scan",
        lambda: (
            ClamAvMalwareScanner("clamav", 3310).scan([b"AX-PLM clean scan probe"]).status
            == "CLEAN"
        ),
        timeout=180,
    )
    check_file_pipeline(suffix)
    print(json.dumps({"status": "passed", "checks": CHECKS}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
