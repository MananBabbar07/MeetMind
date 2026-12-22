from app.security.passwords import hash_password, needs_rehash, verify_password


def test_hash_and_verify_password() -> None:
    raw = "CorrectHorseBatteryStaple!"
    hashed = hash_password(raw)
    assert hashed != raw
    assert hashed.startswith("$argon2id$")
    assert verify_password(raw, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert needs_rehash(hashed) is False


def test_verify_invalid_hash_returns_false() -> None:
    assert verify_password("anything", "not-a-valid-argon2-hash") is False
