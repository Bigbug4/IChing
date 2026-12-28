# -*- coding: utf-8 -*-
"""阶段 7 在线增强集成测试：本地 Mock HTTP Server 覆盖成功、超时、错误码、取消与隐私。"""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from iching.services.app_service import AppService, CastRequest
from iching.services.export import ExportService
from iching.services.history import HistoryRepository
from iching.services.online import (
    ONLINE_NOTICE,
    EnhanceOutcome,
    OnlineConfig,
    OnlineEnhancer,
    build_prompt,
)
from iching.services.secrets_store import MemorySecretBackend, SecretStore

API_KEY = "sk-iching-integration-secret-73fa91"


class _MockState:
    mode = "ok"
    requests: list[dict[str, Any]] = []
    lock = threading.Lock()


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        with _MockState.lock:
            _MockState.requests.append({
                "path": self.path,
                "auth": self.headers.get("Authorization", ""),
                "body": json.loads(raw.decode("utf-8")),
            })
            mode = _MockState.mode

        if mode == "disconnect":
            self.connection.close()
            return
        if mode == "slow":
            time.sleep(1.2)
        if mode == "401":
            self._reply(401, b'{"error":{"message":"bad api key sk-iching-integration-secret-73fa91"}}')
            return
        if mode == "429":
            self._reply(429, b'{"error":{"message":"rate limit"}}')
            return
        if mode == "500":
            self._reply(500, b'{"error":{"message":"server boom"}}')
            return
        if mode == "500_once":
            with _MockState.lock:
                first = len(_MockState.requests) == 1
            if first:
                self._reply(500, b'{"error":{"message":"temporary"}}')
                return
        if mode == "bad_json":
            self._reply(200, b"<html>not json</html>")
            return
        if mode == "empty":
            self._reply(200, b'{"choices":[{"message":{"content":"   "}}]}')
            return
        self._reply(200, json.dumps({
            "model": "mock-model",
            "choices": [{"message": {"content": "文化意象：如静水深流。\n自省提示：缓步而行，留意身边反馈。\n本内容由 AI 生成，仅供拓展思路，不构成决策依据。"}}],
        }).encode("utf-8"))

    def _reply(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def mock_server():
    _MockState.mode = "ok"
    _MockState.requests = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/v1"
    server.shutdown()
    server.server_close()
    thread.join(timeout=3)


@pytest.fixture()
def reading():
    return AppService().cast(CastRequest(question="项目推进节奏", seed_text="20261225"))


def _enhancer(endpoint: str, *, enabled: bool = True, total_timeout: float = 3.0) -> OnlineEnhancer:
    store = SecretStore(backend=MemorySecretBackend())
    store.set(API_KEY)
    config = OnlineConfig(
        enabled=enabled,
        endpoint=endpoint,
        model="mock-model",
        connect_timeout=0.5,
        read_timeout=0.4,
        total_timeout=total_timeout,
        max_retries=1,
    )
    return OnlineEnhancer(config, store)


def test_disabled_and_no_key_never_touch_network(mock_server: str, reading) -> None:
    enhancer = _enhancer(mock_server, enabled=False)
    out = enhancer.enhance(reading)
    assert out.ok is False and out.error_code == "disabled"
    assert not _MockState.requests

    enabled_no_key = OnlineEnhancer(
        OnlineConfig(enabled=True, endpoint=mock_server, model="mock-model"),
        SecretStore(backend=MemorySecretBackend()),
    )
    out = enabled_no_key.enhance(reading)
    assert out.error_code == "no_key"
    assert not _MockState.requests


def test_success_appends_marked_ai_section_and_sends_whitelisted_prompt(mock_server: str, reading) -> None:
    out = _enhancer(mock_server).enhance(reading)
    assert out.ok is True
    assert ONLINE_NOTICE in out.render_block()
    assert "文化意象" in out.text
    assert len(_MockState.requests) == 1
    req = _MockState.requests[0]
    assert req["path"] == "/v1/chat/completions"
    assert req["auth"] == f"Bearer {API_KEY}"
    assert req["body"]["model"] == "mock-model"
    prompt = req["body"]["messages"][1]["content"]
    assert "项目推进节奏" in prompt
    assert reading.primary.name in prompt
    assert API_KEY not in prompt
    assert build_prompt(reading) == prompt


@pytest.mark.parametrize("mode,code", [
    ("401", "http_401"),
    ("429", "http_429"),
    ("500", "http_5xx"),
    ("bad_json", "invalid_json"),
    ("empty", "empty"),
    ("disconnect", "network"),
    ("slow", "timeout"),
])
def test_failures_never_leak_key_and_stay_within_budget(mock_server: str, reading, mode: str, code: str) -> None:
    _MockState.mode = mode
    started = time.monotonic()
    out = _enhancer(mock_server, total_timeout=1.2).enhance(reading)
    elapsed = time.monotonic() - started
    assert out.ok is False
    assert out.error_code == code, f"{mode} -> {out.error_code}"
    assert out.text == ""
    assert API_KEY not in out.error_message
    assert "离线解读" in out.error_message
    assert elapsed < 2.5, f"超时预算失控: {elapsed:.2f}s"


def test_retry_only_on_5xx(mock_server: str, reading) -> None:
    _MockState.mode = "500_once"
    out = _enhancer(mock_server).enhance(reading)
    assert out.ok is True
    assert len(_MockState.requests) == 2

    _MockState.mode = "401"
    _MockState.requests = []
    out = _enhancer(mock_server).enhance(reading)
    assert out.error_code == "http_401"
    assert len(_MockState.requests) == 1


def test_cancel_before_request(mock_server: str, reading) -> None:
    event = threading.Event()
    event.set()
    out = _enhancer(mock_server).enhance(reading, cancel_event=event)
    assert out.error_code == "cancelled"
    assert not _MockState.requests


def test_endpoint_security_and_test_connection(mock_server: str) -> None:
    bad = OnlineConfig(enabled=True, endpoint="http://api.example.com/v1", model="m")
    with pytest.raises(ValueError, match="https"):
        bad.validate()
    assert OnlineConfig(endpoint=f"{mock_server}/chat/completions", model="m").normalized_url().endswith(
        "/chat/completions"
    )
    out = _enhancer(mock_server).test_connection()
    assert out.ok is True


def test_secrets_never_appear_in_config_db_or_export(
    mock_server: str, reading, tmp_path: Path
) -> None:
    from iching.services.settings import SettingsService

    cfg_path = tmp_path / "config.ini"
    settings = SettingsService(cfg_path)
    settings.set_online_config(enabled=True, endpoint=mock_server, model="mock-model")
    store = SecretStore(backend=MemorySecretBackend())
    store.set(API_KEY)
    enhancer = OnlineEnhancer(
        OnlineConfig(enabled=True, endpoint=settings.online_endpoint, model=settings.online_model),
        store,
    )

    history = HistoryRepository(tmp_path / "iching.db")
    history.save(reading, app_version="0.3.0")
    exporter = ExportService(tmp_path / "导出")
    files = [exporter.export(reading, fmt) for fmt in ("md", "html", "json")]

    _ = enhancer.enhance(reading)
    for path in [cfg_path, tmp_path / "iching.db", *files]:
        assert API_KEY not in path.read_text(encoding="utf-8", errors="replace"), path
    assert "key_ref" in cfg_path.read_text(encoding="utf-8")
