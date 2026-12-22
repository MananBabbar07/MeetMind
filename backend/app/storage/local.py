import asyncio
from pathlib import Path

from fastapi import status

from app.errors import AppError


class LocalStorage:
    def __init__(self, root_path: str) -> None:
        self._root = Path(root_path).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        candidate = (self._root / key).resolve()
        if not candidate.is_relative_to(self._root):
            raise AppError(
                code="INVALID_STORAGE_KEY",
                message="Storage key resolves outside root directory",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        return candidate

    async def put_bytes(self, key: str, data: bytes, content_type: str) -> None:
        _ = content_type
        target = self._resolve(key)

        def _write() -> None:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)

        await asyncio.to_thread(_write)

    async def get_bytes(self, key: str) -> bytes:
        target = self._resolve(key)

        def _read() -> bytes:
            if not target.exists():
                raise AppError(
                    code="STORAGE_OBJECT_NOT_FOUND",
                    message="Stored object not found",
                    status_code=status.HTTP_404_NOT_FOUND,
                )
            return target.read_bytes()

        return await asyncio.to_thread(_read)

    async def delete(self, key: str) -> None:
        target = self._resolve(key)

        def _remove() -> None:
            if target.exists():
                target.unlink()

        await asyncio.to_thread(_remove)

    async def exists(self, key: str) -> bool:
        target = self._resolve(key)
        return await asyncio.to_thread(target.exists)

    async def presign_put(self, key: str, content_type: str, expires_seconds: int = 900) -> str:
        _ = (content_type, expires_seconds)
        return f"file://{self._resolve(key)}"

    async def presign_get(self, key: str, expires_seconds: int = 900) -> str:
        _ = expires_seconds
        return f"file://{self._resolve(key)}"
