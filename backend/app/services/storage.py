"""Object storage abstraction: S3/MinIO when configured, local object store fallback."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from backend.app.core.config import web_settings
from backend.app.core.security import safe_join


class ObjectStorageService:
    """Stores and retrieves generated task archives and reports."""

    def __init__(self) -> None:
        self.use_s3 = bool(web_settings.s3_endpoint and web_settings.s3_access_key)
        self._s3 = None
        if self.use_s3:
            import boto3

            self._s3 = boto3.client(
                "s3",
                endpoint_url=web_settings.s3_endpoint,
                aws_access_key_id=web_settings.s3_access_key,
                aws_secret_access_key=web_settings.s3_secret_key,
            )
            try:
                self._s3.head_bucket(Bucket=web_settings.s3_bucket)
            except Exception:
                self._s3.create_bucket(Bucket=web_settings.s3_bucket)

    def put_bytes(self, key: str, data: bytes) -> str:
        if self.use_s3 and self._s3 is not None:
            self._s3.put_object(Bucket=web_settings.s3_bucket, Key=key, Body=data)
            return key
        target = safe_join(web_settings.storage_root, key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return key

    def get_local_path(self, key: str) -> Path:
        if self.use_s3 and self._s3 is not None:
            dest = safe_join(web_settings.storage_root, key)
            dest.parent.mkdir(parents=True, exist_ok=True)
            self._s3.download_file(web_settings.s3_bucket, key, str(dest))
            return dest
        return safe_join(web_settings.storage_root, key)

    def package_directory_to_zip(self, source_dir: Path, object_key: str) -> str:
        tmp_zip = safe_join(web_settings.storage_root, f"{object_key}.tmp")
        tmp_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(source_dir.rglob("*")):
                if item.is_file():
                    zf.write(item, arcname=item.relative_to(source_dir).as_posix())
        if self.use_s3 and self._s3 is not None:
            self.put_bytes(object_key, tmp_zip.read_bytes())
            tmp_zip.unlink(missing_ok=True)
        else:
            final_path = safe_join(web_settings.storage_root, object_key)
            shutil.move(str(tmp_zip), str(final_path))
        return object_key


storage_service = ObjectStorageService()
