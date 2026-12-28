# -*- coding: utf-8 -*-
"""密钥存储单测：引用名校验、掩码、后端切换与无明文落盘。"""

from __future__ import annotations

import pytest

from iching.services.secrets_store import (
    DEFAULT_KEY_REF,
    MemorySecretBackend,
    SecretStore,
    SecretStoreError,
    mask_secret,
    validate_ref,
)


def test_ref_validation_and_mask() -> None:
    assert validate_ref(DEFAULT_KEY_REF) == DEFAULT_KEY_REF
    assert mask_secret(None) == "未配置"
    secret = "sk-test-super-secret-9876543210"
    masked = mask_secret(secret)
    assert "secret" not in masked and "9876" not in masked
    for bad in ("", "../secret", "a b", "中文", "x" * 65):
        with pytest.raises(ValueError):
            validate_ref(bad)


def test_secret_store_roundtrip_and_delete() -> None:
    backend = MemorySecretBackend()
    store = SecretStore(backend=backend)
    assert store.backend_name == "memory"
    assert store.has() is False
    assert store.get() is None

    store.set("  sk-abc123  ")
    assert store.get() == "sk-abc123"
    assert store.has() is True
    assert store.delete() is True
    assert store.delete() is False
    assert store.get() is None

    with pytest.raises(ValueError):
        store.set("   ")
    with pytest.raises(ValueError):
        store.set("x" * 5000)


def test_unsupported_platform_never_writes_plaintext(tmp_path) -> None:
    class BrokenBackend:
        name = "broken"

        def read(self, target: str):
            raise SecretStoreError("unavailable")

        def write(self, target: str, secret: str) -> None:
            raise SecretStoreError("unavailable")

        def delete(self, target: str) -> bool:
            raise SecretStoreError("unavailable")

    store = SecretStore(backend=BrokenBackend())
    assert store.get() is None
    with pytest.raises(SecretStoreError):
        store.set("sk-should-never-be-written")
