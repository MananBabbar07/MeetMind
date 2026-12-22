import asyncio
from typing import Any

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError
from fastapi import status

from app.errors import AppError


class S3Storage:
    def __init__(
        self,
        *,
        endpoint_url: str,
        public_endpoint_url: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        region: str,
    ) -> None:
        self._bucket = bucket
        self._endpoint_url = endpoint_url
        self._public_endpoint_url = public_endpoint_url or endpoint_url
        self._access_key = access_key
        self._secret_key = secret_key
        self._region = region
        self._client: Any = None
        self._public_client: Any = None
        self._bucket_checked = False

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = boto3.client(
                "s3",
                endpoint_url=self._endpoint_url,
                aws_access_key_id=self._access_key,
                aws_secret_access_key=self._secret_key,
                region_name=self._region,
                config=Config(signature_version="s3v4"),
            )
        return self._client

    def _get_public_client(self) -> Any:
        if self._public_client is None:
            self._public_client = boto3.client(
                "s3",
                endpoint_url=self._public_endpoint_url,
                aws_access_key_id=self._access_key,
                aws_secret_access_key=self._secret_key,
                region_name=self._region,
                config=Config(signature_version="s3v4"),
            )
        return self._public_client

    def _ensure_bucket_sync(self) -> None:
        if self._bucket_checked:
            return
        client = self._get_client()
        try:
            client.head_bucket(Bucket=self._bucket)
        except ClientError:
            client.create_bucket(Bucket=self._bucket)
        self._bucket_checked = True

    async def put_bytes(self, key: str, data: bytes, content_type: str) -> None:
        def _upload() -> None:
            self._ensure_bucket_sync()
            self._get_client().put_object(
                Bucket=self._bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )

        await asyncio.to_thread(_upload)

    async def get_bytes(self, key: str) -> bytes:
        def _download() -> bytes:
            try:
                response = self._get_client().get_object(Bucket=self._bucket, Key=key)
                body: bytes = response["Body"].read()
                return body
            except ClientError as exc:
                raise AppError(
                    code="STORAGE_OBJECT_NOT_FOUND",
                    message="Stored object not found",
                    status_code=status.HTTP_404_NOT_FOUND,
                ) from exc

        return await asyncio.to_thread(_download)

    async def delete(self, key: str) -> None:
        def _remove() -> None:
            self._get_client().delete_object(Bucket=self._bucket, Key=key)

        await asyncio.to_thread(_remove)

    async def exists(self, key: str) -> bool:
        def _head() -> bool:
            try:
                self._get_client().head_object(Bucket=self._bucket, Key=key)
                return True
            except ClientError:
                return False

        return await asyncio.to_thread(_head)

    async def presign_put(self, key: str, content_type: str, expires_seconds: int = 900) -> str:
        def _presign() -> str:
            self._ensure_bucket_sync()
            url: str = self._get_public_client().generate_presigned_url(
                "put_object",
                Params={"Bucket": self._bucket, "Key": key, "ContentType": content_type},
                ExpiresIn=expires_seconds,
            )
            return url

        return await asyncio.to_thread(_presign)

    async def presign_get(self, key: str, expires_seconds: int = 900) -> str:
        def _presign() -> str:
            url: str = self._get_public_client().generate_presigned_url(
                "get_object",
                Params={"Bucket": self._bucket, "Key": key},
                ExpiresIn=expires_seconds,
            )
            return url

        return await asyncio.to_thread(_presign)
