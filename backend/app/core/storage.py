"""Storage provider abstraction supporting local filesystem MVP and cloud object storage migration."""

from abc import ABC, abstractmethod
from pathlib import Path
import shutil
from typing import BinaryIO

from app.core.config import get_settings


class StorageProvider(ABC):
    """Abstract object storage interface for audio files and generated assets."""

    @abstractmethod
    def save_stream(self, relative_key: str, stream: BinaryIO) -> str:
        """Persist a binary stream under relative_key and return the storage key."""

    @abstractmethod
    def save_bytes(self, relative_key: str, data: bytes) -> str:
        """Persist raw bytes under relative_key and return the storage key."""

    @abstractmethod
    def resolve_local_path(self, relative_key: str) -> Path:
        """Return a safe local path for reading/streaming."""

    @abstractmethod
    def delete(self, relative_key: str) -> bool:
        """Delete an object by key."""

    @abstractmethod
    def exists(self, relative_key: str) -> bool:
        """Check whether an object exists."""


class LocalStorageProvider(StorageProvider):
    """Local filesystem storage provider with strict path-traversal protection."""

    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir.resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, relative_key: str) -> Path:
        clean_key = relative_key.lstrip("/")
        candidate = (self.root_dir / clean_key).resolve()
        if candidate != self.root_dir and self.root_dir not in candidate.parents:
            raise ValueError(f"Unsafe storage key outside root directory: {relative_key}")
        return candidate

    def save_stream(self, relative_key: str, stream: BinaryIO) -> str:
        dest = self._safe_path(relative_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as f:
            shutil.copyfileobj(stream, f, length=1024 * 1024)
        return relative_key.lstrip("/")

    def save_bytes(self, relative_key: str, data: bytes) -> str:
        dest = self._safe_path(relative_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return relative_key.lstrip("/")

    def resolve_local_path(self, relative_key: str) -> Path:
        return self._safe_path(relative_key)

    def delete(self, relative_key: str) -> bool:
        path = self._safe_path(relative_key)
        if path.exists() and path.is_file():
            path.unlink()
            return True
        return False

    def exists(self, relative_key: str) -> bool:
        path = self._safe_path(relative_key)
        return path.exists() and path.is_file()


class CloudObjectStorageProvider(StorageProvider):
    """
    Placeholder adapter documenting the production S3 / GCS migration path.
    Implement with boto3 or google-cloud-storage using signed URLs and KMS encryption.
    """

    def save_stream(self, relative_key: str, stream: BinaryIO) -> str:
        raise NotImplementedError("Configure S3/GCS SDK credentials for cloud object storage.")

    def save_bytes(self, relative_key: str, data: bytes) -> str:
        raise NotImplementedError("Configure S3/GCS SDK credentials for cloud object storage.")

    def resolve_local_path(self, relative_key: str) -> Path:
        raise NotImplementedError("Cloud storage uses signed URLs or temporary local cache.")

    def delete(self, relative_key: str) -> bool:
        raise NotImplementedError("Configure S3/GCS SDK credentials for cloud object storage.")

    def exists(self, relative_key: str) -> bool:
        raise NotImplementedError("Configure S3/GCS SDK credentials for cloud object storage.")


def get_storage_provider() -> StorageProvider:
    """Factory returning configured StorageProvider."""
    settings = get_settings()
    if settings.STORAGE_BACKEND.lower() == "local":
        return LocalStorageProvider(settings.storage_root)
    if settings.STORAGE_BACKEND.lower() in {"s3", "gcs", "cloud"}:
        return CloudObjectStorageProvider()
    raise ValueError(f"Unsupported STORAGE_BACKEND: {settings.STORAGE_BACKEND}")
