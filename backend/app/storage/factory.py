from app.config import Settings, get_settings
from app.storage.interface import Storage
from app.storage.local import LocalStorage
from app.storage.s3 import S3Storage


def build_storage(settings: Settings | None = None) -> Storage:
    resolved = settings or get_settings()
    if resolved.storage_backend == "local":
        return LocalStorage(resolved.local_storage_path)
    return S3Storage(
        endpoint_url=resolved.s3_endpoint_url,
        public_endpoint_url=resolved.s3_public_endpoint_url,
        access_key=resolved.s3_access_key,
        secret_key=resolved.s3_secret_key,
        bucket=resolved.s3_bucket,
        region=resolved.s3_region,
    )
