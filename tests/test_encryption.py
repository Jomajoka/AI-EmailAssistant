from app.security.encryption import (
    ENCRYPTED_PREFIX,
    decrypt_value,
    encrypt_value,
    is_encrypted,
)


def test_round_trip():
    token = encrypt_value("Quarterly report attached ✓")
    assert token.startswith(ENCRYPTED_PREFIX)
    assert decrypt_value(token) == "Quarterly report attached ✓"


def test_none_passes_through():
    assert encrypt_value(None) is None
    assert decrypt_value(None) is None


def test_already_encrypted_value_is_not_encrypted_twice():
    token = encrypt_value("hello")
    assert encrypt_value(token) == token


def test_plaintext_is_returned_unchanged_by_decrypt():
    # Rows written before encryption was added are still plain text.
    assert not is_encrypted("legacy value")
    assert decrypt_value("legacy value") == "legacy value"
