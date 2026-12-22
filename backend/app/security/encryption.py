import base64
import hashlib
import os
from dataclasses import dataclass
from typing import Protocol

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import Settings


@dataclass(frozen=True)
class EncryptedBlob:
    ciphertext: str
    nonce: str
    wrapped_dek: str
    key_id: str


class KeyProvider(Protocol):
    @property
    def active_key_id(self) -> str: ...

    def encrypt(self, plaintext: str) -> EncryptedBlob: ...

    def decrypt(self, blob: EncryptedBlob) -> str: ...


def _decode_key(raw_key: str) -> bytes:
    cleaned = raw_key.strip()
    try:
        decoded = base64.b64decode(cleaned, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 encryption key") from exc
    if len(decoded) != 32:
        raise ValueError("AES-256-GCM encryption key must be exactly 32 bytes")
    return decoded


def _parse_keyring(raw: str) -> dict[str, bytes]:
    keys: dict[str, bytes] = {}
    for entry in raw.split(","):
        item = entry.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError("PII_ENCRYPTION_KEYS entries must follow key_id:base64_key")
        key_id, raw_key = item.split(":", 1)
        keys[key_id.strip()] = _decode_key(raw_key)
    return keys


class EnvKeyProvider:
    def __init__(self, keys: dict[str, bytes], active_key_id: str) -> None:
        if active_key_id not in keys:
            raise ValueError(f"Active encryption key id '{active_key_id}' not found in keyring")
        self._keys = dict(keys)
        self._active_key_id = active_key_id

    @property
    def active_key_id(self) -> str:
        return self._active_key_id

    def encrypt(self, plaintext: str) -> EncryptedBlob:
        kek = self._keys[self._active_key_id]
        dek = os.urandom(32)
        data_nonce = os.urandom(12)
        wrap_nonce = os.urandom(12)
        ciphertext = AESGCM(dek).encrypt(data_nonce, plaintext.encode("utf-8"), None)
        wrapped = wrap_nonce + AESGCM(kek).encrypt(wrap_nonce, dek, None)
        return EncryptedBlob(
            ciphertext=base64.b64encode(ciphertext).decode("ascii"),
            nonce=base64.b64encode(data_nonce).decode("ascii"),
            wrapped_dek=base64.b64encode(wrapped).decode("ascii"),
            key_id=self._active_key_id,
        )

    def decrypt(self, blob: EncryptedBlob) -> str:
        kek = self._keys.get(blob.key_id)
        if kek is None:
            raise KeyError(f"Unknown encryption key id '{blob.key_id}'")
        wrapped_raw = base64.b64decode(blob.wrapped_dek)
        wrap_nonce = wrapped_raw[:12]
        wrapped_dek = wrapped_raw[12:]
        dek = AESGCM(kek).decrypt(wrap_nonce, wrapped_dek, None)
        data_nonce = base64.b64decode(blob.nonce)
        ciphertext = base64.b64decode(blob.ciphertext)
        plaintext = AESGCM(dek).decrypt(data_nonce, ciphertext, None)
        return plaintext.decode("utf-8")


def build_key_provider(settings: Settings) -> KeyProvider:
    if settings.pii_encryption_keys.strip():
        keys = _parse_keyring(settings.pii_encryption_keys)
        return EnvKeyProvider(keys=keys, active_key_id=settings.pii_active_key_id)
    if settings.environment in ("staging", "production"):
        raise RuntimeError("PII_ENCRYPTION_KEYS must be configured in staging and production")
    derived = hashlib.sha256(f"meetmind-pii:{settings.jwt_secret_key}".encode()).digest()
    return EnvKeyProvider(
        keys={settings.pii_active_key_id: derived}, active_key_id=settings.pii_active_key_id
    )
