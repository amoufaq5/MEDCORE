"""PHI encryption utilities using AES-256-GCM."""

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def get_encryption_key(key_b64: str) -> bytes:
    """Decode base64-encoded 32-byte AES key."""
    key = base64.b64decode(key_b64)
    if len(key) != 32:
        raise ValueError("PHI_ENCRYPTION_KEY must be exactly 32 bytes")
    return key


def encrypt_phi(plaintext: str, key_b64: str) -> str:
    """Encrypt a plaintext string using AES-256-GCM. Returns base64(nonce + ciphertext)."""
    if not plaintext:
        return ""
    key = get_encryption_key(key_b64)
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.b64encode(nonce + ciphertext).decode("utf-8")


def decrypt_phi(encrypted: str, key_b64: str) -> str:
    """Decrypt a base64(nonce + ciphertext) string back to plaintext."""
    if not encrypted:
        return ""
    key = get_encryption_key(key_b64)
    raw = base64.b64decode(encrypted)
    nonce = raw[:12]
    ciphertext = raw[12:]
    aesgcm = AESGCM(key)
    plaintext = aesgcm.decrypt(nonce, ciphertext, None)
    return plaintext.decode("utf-8")
