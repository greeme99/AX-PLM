from __future__ import annotations

import hashlib
import logging
import socket
import struct
import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import select

from .config import get_settings
from .database import SessionLocal
from .models import FileUploadSession, utc_now
from .schemas import FileScanResult
from .services import active_checkout, finalize_file_upload_session
from .storage import ObjectStorage, get_object_storage

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScanObservation:
    status: str
    sha256: str
    size_bytes: int
    detail: str | None = None


class MalwareScanner(Protocol):
    def scan(self, chunks: Iterable[bytes]) -> ScanObservation: ...


class ClamAvMalwareScanner:
    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port

    def scan(self, chunks: Iterable[bytes]) -> ScanObservation:
        digest = hashlib.sha256()
        size_bytes = 0
        with socket.create_connection((self.host, self.port), timeout=30) as connection:
            connection.sendall(b"zINSTREAM\0")
            for chunk in chunks:
                digest.update(chunk)
                size_bytes += len(chunk)
                connection.sendall(struct.pack("!I", len(chunk)))
                connection.sendall(chunk)
            connection.sendall(struct.pack("!I", 0))
            response = bytearray()
            while not response.endswith(b"\0"):
                packet = connection.recv(4096)
                if not packet:
                    break
                response.extend(packet)
        detail = response.rstrip(b"\0").decode("utf-8", errors="replace")
        if detail.endswith(" OK"):
            status = "CLEAN"
            error = None
        elif " FOUND" in detail:
            status = "INFECTED"
            error = detail
        else:
            status = "ERROR"
            error = detail or "ClamAV returned an empty response"
        return ScanObservation(status, digest.hexdigest(), size_bytes, error)


def process_once(
    storage: ObjectStorage, scanner: MalwareScanner, limit: int = 25
) -> tuple[int, int]:
    processed = 0
    failed = 0
    with SessionLocal() as db:
        sessions = list(
            db.scalars(
                select(FileUploadSession)
                .where(FileUploadSession.status == "AWAITING_UPLOAD")
                .order_by(FileUploadSession.created_at)
                .limit(limit)
                .with_for_update(skip_locked=True)
            ).all()
        )
        for upload_session in sessions:
            expires_at = upload_session.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=utc_now().tzinfo)
            if expires_at <= utc_now():
                upload_session.status = "EXPIRED"
                upload_session.completed_at = utc_now()
                db.commit()
                processed += 1
                continue
            try:
                observation = scanner.scan(storage.iter_object(upload_session.object_key))
                status = observation.status
                detail = observation.detail
                if (
                    observation.sha256 != upload_session.expected_sha256
                    or observation.size_bytes != upload_session.expected_size_bytes
                ):
                    status = "ERROR"
                    detail = "Observed file size or SHA-256 differs from the upload declaration"
                promoted_object_key = None
                if status == "CLEAN":
                    revision = upload_session.document_revision
                    db.refresh(revision)  # 다른 프로세스의 최신 체크아웃을 읽는다.
                    holder = active_checkout(revision)
                    if holder is not None and holder != upload_session.created_by:
                        # 일시적 잠금이다: 파일을 지우지 않고 다음 폴링에서 재시도한다.
                        # 업로드 세션 만료가 상한이며, finalize도 잠금을 다시 막는다.
                        continue
                if status == "CLEAN":
                    promoted_object_key = (
                        f"documents/{revision.document_id}/{revision.id}/"
                        f"{upload_session.id}/{upload_session.file_name}"
                    )
                    storage.copy_object(upload_session.object_key, promoted_object_key)
                finalize_file_upload_session(
                    db,
                    upload_session.id,
                    FileScanResult(
                        status=status,
                        observed_sha256=observation.sha256,
                        observed_size_bytes=observation.size_bytes,
                        error=detail,
                        promoted_object_key=promoted_object_key,
                    ),
                    actor="file-scanner",
                    correlation_id=f"file-scan:{upload_session.id}",
                )
                storage.remove_object(upload_session.object_key)
                processed += 1
            except Exception as exc:  # retry transient storage, scanner, and database failures
                db.rollback()
                # 사용자에게 보이는 사유에는 예외 원문(호스트·자격 등)을 넣지 않고 로그에만 남긴다.
                logger.exception("file scan attempt failed", extra={"upload": upload_session.id})
                upload_session.error = f"Scan attempt failed ({type(exc).__name__}); retrying"
                db.commit()
                failed += 1
    return processed, failed


def run_forever() -> None:
    settings = get_settings()
    storage = get_object_storage()
    storage.ensure_bucket()
    scanner = ClamAvMalwareScanner(settings.clamav_host, settings.clamav_port)
    while True:
        processed, _ = process_once(storage, scanner)
        if processed == 0:
            time.sleep(settings.file_scanner_poll_seconds)


if __name__ == "__main__":
    run_forever()
