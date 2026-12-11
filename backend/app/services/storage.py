import logging
from pathlib import Path
from typing import Protocol

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class StorageService(Protocol):
    def ensure_bucket(self) -> None: ...

    def upload_bytes(self, key: str, data: bytes, content_type: str) -> None: ...

    def download_bytes(self, key: str) -> bytes: ...

    def delete_object(self, key: str) -> None: ...


class LocalObjectStorageService:
    """Filesystem-backed object storage for local development and Docker Compose."""

    def __init__(self, base_dir: str, bucket_name: str = "careerpilot-resumes") -> None:
        self.base_dir = Path(base_dir).resolve()
        self.bucket_dir = self.base_dir / bucket_name

    def _resolve_key(self, key: str) -> Path:
        clean_key = key.lstrip("/")
        target = (self.bucket_dir / clean_key).resolve()
        if not str(target).startswith(str(self.bucket_dir)):
            raise ValueError(f"Invalid storage key: {key}")
        return target

    def ensure_bucket(self) -> None:
        self.bucket_dir.mkdir(parents=True, exist_ok=True)

    def upload_bytes(self, key: str, data: bytes, content_type: str) -> None:
        self.ensure_bucket()
        target = self._resolve_key(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def download_bytes(self, key: str) -> bytes:
        target = self._resolve_key(key)
        if not target.exists():
            raise FileNotFoundError(f"Object not found in storage: {key}")
        return target.read_bytes()

    def delete_object(self, key: str) -> None:
        target = self._resolve_key(key)
        if target.exists():
            target.unlink()


class S3StorageService:
    """S3-compatible object storage client (MinIO / AWS S3)."""

    def __init__(
        self,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        bucket_name: str,
        region_name: str = "us-east-1",
    ) -> None:
        self.bucket_name = bucket_name
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region_name,
            config=Config(signature_version="s3v4"),
        )

    def ensure_bucket(self) -> None:
        try:
            self._client.head_bucket(Bucket=self.bucket_name)
        except ClientError:
            try:
                self._client.create_bucket(Bucket=self.bucket_name)
            except ClientError as exc:
                logger.warning("Bucket creation check for %s: %s", self.bucket_name, exc)

    def upload_bytes(self, key: str, data: bytes, content_type: str) -> None:
        self.ensure_bucket()
        self._client.put_object(
            Bucket=self.bucket_name,
            Key=key,
            Body=data,
            ContentType=content_type,
        )

    def download_bytes(self, key: str) -> bytes:
        response = self._client.get_object(Bucket=self.bucket_name, Key=key)
        return response["Body"].read()

    def delete_object(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self.bucket_name, Key=key)
        except ClientError as exc:
            logger.warning("Failed to delete S3 object %s: %s", key, exc)


def get_storage_service() -> StorageService:
    settings = get_settings()
    if settings.S3_ENDPOINT_URL.strip():
        return S3StorageService(
            endpoint_url=settings.S3_ENDPOINT_URL,
            access_key=settings.S3_ACCESS_KEY,
            secret_key=settings.S3_SECRET_KEY,
            bucket_name=settings.S3_BUCKET_NAME,
            region_name=settings.S3_REGION,
        )
    return LocalObjectStorageService(
        base_dir=settings.LOCAL_STORAGE_DIR,
        bucket_name=settings.S3_BUCKET_NAME,
    )
