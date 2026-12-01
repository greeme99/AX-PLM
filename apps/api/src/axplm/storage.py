from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta
from functools import lru_cache
from typing import Protocol

from minio import Minio
from minio.commonconfig import CopySource

from .config import get_settings


class ObjectStorage(Protocol):
    def presigned_put(self, object_key: str, expires: timedelta) -> str: ...

    def ensure_bucket(self) -> None: ...

    def iter_object(self, object_key: str) -> Iterable[bytes]: ...

    def copy_object(self, source_key: str, destination_key: str) -> None: ...

    def remove_object(self, object_key: str) -> None: ...


class MinioObjectStorage:
    def __init__(self) -> None:
        settings = get_settings()
        self.bucket = settings.minio_bucket
        self.client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )

    def presigned_put(self, object_key: str, expires: timedelta) -> str:
        return self.client.presigned_put_object(self.bucket, object_key, expires=expires)

    def ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)

    def iter_object(self, object_key: str) -> Iterable[bytes]:
        response = self.client.get_object(self.bucket, object_key)
        try:
            while chunk := response.read(1024 * 1024):
                yield chunk
        finally:
            response.close()
            response.release_conn()

    def copy_object(self, source_key: str, destination_key: str) -> None:
        self.client.copy_object(self.bucket, destination_key, CopySource(self.bucket, source_key))

    def remove_object(self, object_key: str) -> None:
        self.client.remove_object(self.bucket, object_key)


@lru_cache
def get_object_storage() -> ObjectStorage:
    return MinioObjectStorage()
