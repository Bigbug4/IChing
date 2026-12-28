# -*- coding: utf-8 -*-
"""API 密钥隔离存储（阶段 7）：Windows 凭据管理器优先，DPAPI 加密文件兜底。

硬约束：
- 配置文件、历史库、学习库、导出文件、日志均不保存明文密钥；配置只保存 key_ref。
- 非 Windows 或系统 API 不可用时只报错，绝不退化为明文存储。
- 密钥读取结果仅留在内存中，界面以掩码显示，错误文案不回显密钥。
"""

from __future__ import annotations

import base64
import ctypes
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Protocol

from .history import default_data_dir

REF_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
DEFAULT_KEY_REF = "iching_online_api_key"
TARGET_PREFIX = "IChingDesktop/"
MAX_SECRET_LENGTH = 4096
CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2


class SecretStoreError(RuntimeError):
    """凭据读写失败或当前环境不支持安全存储。"""


class SecretBackend(Protocol):
    """可注入的后端协议，便于单元测试。"""

    name: str

    def read(self, target: str) -> Optional[str]: ...
    def write(self, target: str, secret: str) -> None: ...
    def delete(self, target: str) -> bool: ...


def validate_ref(key_ref: str) -> str:
    if not REF_PATTERN.fullmatch(key_ref):
        raise ValueError("密钥引用名仅允许字母、数字、下划线、点或连字符（最长 64 字符）")
    return key_ref


def mask_secret(secret: Optional[str]) -> str:
    """界面显示用掩码；不泄露任何密钥字符。"""
    return "••••••••（已配置）" if secret else "未配置"


class MemorySecretBackend:
    """仅用于测试的纯内存后端；生产代码不得使用它持久化密钥。"""

    name = "memory"

    def __init__(self) -> None:
        self._data: dict[str, str] = {}

    def read(self, target: str) -> Optional[str]:
        return self._data.get(target)

    def write(self, target: str, secret: str) -> None:
        self._data[target] = secret

    def delete(self, target: str) -> bool:
        return self._data.pop(target, None) is not None


class WinCredBackend:
    """通过 Win32 Credential Manager API 读写通用凭据（Windows 原生 DPAPI 保护）。"""

    name = "wincred"

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise SecretStoreError("Windows 凭据管理器仅在 Windows 可用")
        from ctypes import wintypes

        class _FileTime(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        class _CredentialW(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD),
                ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPCWSTR),
                ("Comment", wintypes.LPCWSTR),
                ("LastWritten", _FileTime),
                ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPCWSTR),
                ("UserName", wintypes.LPCWSTR),
            ]

        self._credential_cls = _CredentialW
        try:
            advapi = ctypes.WinDLL("advapi32", use_last_error=True)
        except OSError as exc:
            raise SecretStoreError(f"无法加载 advapi32: {exc}") from exc

        self._write_fn = advapi.CredWriteW
        self._write_fn.argtypes = [ctypes.POINTER(_CredentialW), wintypes.DWORD]
        self._write_fn.restype = wintypes.BOOL

        self._read_fn = advapi.CredReadW
        self._read_fn.argtypes = [
            wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(_CredentialW)),
        ]
        self._read_fn.restype = wintypes.BOOL

        self._delete_fn = advapi.CredDeleteW
        self._delete_fn.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self._delete_fn.restype = wintypes.BOOL

        self._free_fn = advapi.CredFree
        self._free_fn.argtypes = [ctypes.c_void_p]
        self._free_fn.restype = None

    def read(self, target: str) -> Optional[str]:
        ptr = ctypes.POINTER(self._credential_cls)()
        ok = self._read_fn(target, CRED_TYPE_GENERIC, 0, ctypes.byref(ptr))
        if not ok:
            err = ctypes.get_last_error()
            if err == 1168:  # ERROR_NOT_FOUND
                return None
            raise SecretStoreError(f"读取 Windows 凭据失败（错误码 {err}）")
        try:
            cred = ptr.contents
            size = cred.CredentialBlobSize
            if not cred.CredentialBlob or size <= 0:
                return None
            raw = ctypes.string_at(cred.CredentialBlob, size)
            return raw.decode("utf-8")
        finally:
            self._free_fn(ctypes.cast(ptr, ctypes.c_void_p))

    def write(self, target: str, secret: str) -> None:
        data = secret.encode("utf-8")
        if len(data) > 2560:
            raise SecretStoreError("Windows 凭据管理器单条凭据不得超过 2560 字节")
        buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        cred = self._credential_cls()
        cred.Type = CRED_TYPE_GENERIC
        cred.TargetName = target
        cred.CredentialBlobSize = len(data)
        cred.CredentialBlob = buf
        cred.Persist = CRED_PERSIST_LOCAL_MACHINE
        if not self._write_fn(ctypes.byref(cred), 0):
            raise SecretStoreError(f"写入 Windows 凭据失败（错误码 {ctypes.get_last_error()}）")

    def delete(self, target: str) -> bool:
        if self._delete_fn(target, CRED_TYPE_GENERIC, 0):
            return True
        err = ctypes.get_last_error()
        if err == 1168:
            return False
        raise SecretStoreError(f"删除 Windows 凭据失败（错误码 {err}）")


class DpapiFileBackend:
    """DPAPI 加密文件兜底：只在 %LOCALAPPDATA%\\IChing 写入密文。"""

    name = "dpapi"

    def __init__(self, path: Optional[Path] = None) -> None:
        if sys.platform != "win32":
            raise SecretStoreError("DPAPI 仅在 Windows 可用")
        from ctypes import wintypes

        class _Blob(ctypes.Structure):
            _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

        self._blob_cls = _Blob
        try:
            crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        except OSError as exc:
            raise SecretStoreError(f"无法加载 crypt32: {exc}") from exc
        self._protect = crypt32.CryptProtectData
        self._protect.argtypes = [
            ctypes.POINTER(_Blob), wintypes.LPCWSTR, ctypes.POINTER(_Blob),
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob),
        ]
        self._protect.restype = wintypes.BOOL
        self._unprotect = crypt32.CryptUnprotectData
        self._unprotect.argtypes = [
            ctypes.POINTER(_Blob), ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(_Blob),
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_Blob),
        ]
        self._unprotect.restype = wintypes.BOOL
        self._local_free = ctypes.windll.kernel32.LocalFree
        self._local_free.argtypes = [ctypes.c_void_p]
        self._local_free.restype = ctypes.c_void_p
        self.path = Path(path) if path is not None else default_data_dir() / "secrets.dpapi"

    def _crypt(self, data: bytes, encrypt: bool) -> bytes:
        src_buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        src = self._blob_cls(len(data), src_buf)
        dst = self._blob_cls()
        fn = self._protect if encrypt else self._unprotect
        if not fn(ctypes.byref(src), None, None, None, None, 0, ctypes.byref(dst)):
            raise SecretStoreError(f"DPAPI 加解密失败（错误码 {ctypes.get_last_error()}）")
        try:
            return ctypes.string_at(dst.pbData, dst.cbData)
        finally:
            self._local_free(dst.pbData)

    def _load(self) -> dict[str, str]:
        if not self.path.is_file():
            return {}
        try:
            payload = json.loads(self._crypt(self.path.read_bytes(), False).decode("utf-8"))
            return payload if isinstance(payload, dict) else {}
        except (OSError, ValueError, UnicodeDecodeError, SecretStoreError) as exc:
            raise SecretStoreError(f"DPAPI 凭据文件不可读: {exc}") from exc

    def _save(self, data: dict[str, str]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        cipher = self._crypt(json.dumps(data, ensure_ascii=False).encode("utf-8"), True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            tmp.write_bytes(cipher)
            os.replace(tmp, self.path)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            raise SecretStoreError(f"保存 DPAPI 凭据失败: {exc}") from exc

    def read(self, target: str) -> Optional[str]:
        return self._load().get(target)

    def write(self, target: str, secret: str) -> None:
        data = self._load()
        data[target] = secret
        self._save(data)

    def delete(self, target: str) -> bool:
        data = self._load()
        if target not in data:
            return False
        del data[target]
        self._save(data)
        return True


class UnavailableSecretBackend:
    """系统不支持安全存储时的空后端：只读空、写入报错，绝不落明文。"""

    name = "unavailable"

    def read(self, target: str) -> Optional[str]:
        return None

    def write(self, target: str, secret: str) -> None:
        raise SecretStoreError("当前系统不支持安全密钥存储")

    def delete(self, target: str) -> bool:
        return False


@dataclass
class SecretStore:
    """按 key_ref 存取 API 密钥，自动挑选可用后端。"""

    backend: Optional[SecretBackend] = None

    def __post_init__(self) -> None:
        if self.backend is None:
            self.backend = self._choose_backend()

    @staticmethod
    def _choose_backend() -> SecretBackend:
        for factory in (WinCredBackend, DpapiFileBackend):
            try:
                return factory()
            except SecretStoreError:
                continue
        raise SecretStoreError("当前系统不支持安全密钥存储（需要 Windows 凭据管理器或 DPAPI）")

    @property
    def backend_name(self) -> str:
        return self.backend.name if self.backend else "unavailable"

    @staticmethod
    def target(key_ref: str) -> str:
        return TARGET_PREFIX + validate_ref(key_ref)

    def get(self, key_ref: str = DEFAULT_KEY_REF) -> Optional[str]:
        try:
            return self.backend.read(self.target(key_ref))  # type: ignore[union-attr]
        except SecretStoreError:
            return None

    def set(self, secret: str, key_ref: str = DEFAULT_KEY_REF) -> None:
        secret = secret.strip()
        if not secret:
            raise ValueError("密钥不能为空")
        if len(secret) > MAX_SECRET_LENGTH:
            raise ValueError(f"密钥长度不得超过 {MAX_SECRET_LENGTH} 字符")
        self.backend.write(self.target(key_ref), secret)  # type: ignore[union-attr]

    def delete(self, key_ref: str = DEFAULT_KEY_REF) -> bool:
        return self.backend.delete(self.target(key_ref))  # type: ignore[union-attr]

    def has(self, key_ref: str = DEFAULT_KEY_REF) -> bool:
        return bool(self.get(key_ref))
