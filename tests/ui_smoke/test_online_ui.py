# -*- coding: utf-8 -*-
"""阶段 7 UI 冒烟：在线设置、密钥掩码、测试连接、结果页追加与失败降级。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PySide6.QtWidgets import QCheckBox, QGroupBox, QLabel, QLineEdit, QPushButton

from iching.services.app_service import AppService, CastRequest
from iching.services.history import HistoryRepository
from iching.services.online import ONLINE_NOTICE, OnlineConfig, OnlineEnhancer
from iching.services.secrets_store import MemorySecretBackend, SecretStore
from iching.services.settings import SettingsService
from iching.ui.main_window import MainWindow

pytestmark = pytest.mark.usefixtures("qapp")

SECRET = "sk-ui-smoke-secret-9911"


def _transport_factory(state: dict):
    def transport(url: str, headers: dict[str, str], body: bytes, timeout: float) -> tuple[int, bytes]:
        state["calls"] += 1
        state["auth"] = headers.get("Authorization", "")
        if state["mode"] == "401":
            return 401, b'{"error":{"message":"unauthorized"}}'
        return 200, json.dumps({
            "model": "mock-model",
            "choices": [{"message": {"content": "文化意象：静水流深。\n本内容由 AI 生成，仅供拓展思路，不构成决策依据。"}}],
        }).encode("utf-8")
    return transport


@pytest.fixture()
def window(tmp_path: Path):
    service = AppService()
    settings = SettingsService(tmp_path / "config.ini")
    secrets = SecretStore(backend=MemorySecretBackend())
    state = {"mode": "ok", "calls": 0, "auth": ""}
    online = OnlineEnhancer(
        OnlineConfig(enabled=False, endpoint="", model=""),
        secrets,
        transport=_transport_factory(state),
    )
    win = MainWindow(
        service,
        history=HistoryRepository(tmp_path / "iching.db"),
        settings=settings,
        secrets=secrets,
        online=online,
    )
    win.show()
    return win, settings, secrets, state


def test_online_settings_save_test_and_secret_isolation(window, qtbot) -> None:
    win, settings, secrets, state = window
    page = win.settings_page
    page.online_enabled_check.setChecked(True)
    page.online_endpoint_input.setText("https://api.example.com/v1")
    page.online_model_input.setText("mock-model")
    page.online_key_input.setText(SECRET)
    page.online_save_button.click()

    assert settings.online_enabled is True
    assert secrets.get() == SECRET
    assert "••••" in page.online_key_state.text()
    assert SECRET not in settings.path.read_text(encoding="utf-8")

    page.online_test_button.click()
    qtbot.waitUntil(lambda: "连接成功" in page.online_status_label.text(), timeout=5000)
    assert state["auth"] == f"Bearer {SECRET}"


def test_result_page_appends_ai_and_degrades_on_failure(window, qtbot) -> None:
    win, settings, secrets, state = window
    settings.set_online_config(enabled=True, endpoint="https://api.example.com/v1", model="mock-model")
    secrets.set(SECRET)
    win._on_online_settings_changed()

    win.cast_page.seed_input.setText("20261225")
    win.cast_page.cast_button.click()
    expected = win.service.cast(CastRequest(seed_text="20261225"))
    assert win.result_page.online_button.isEnabled() is True

    win.result_page.online_button.click()
    qtbot.waitUntil(lambda: win.result_page.online_card.isVisible(), timeout=5000)
    ai_text = win.result_page.findChild(QLabel, "onlineEnhancedText").text()
    assert ONLINE_NOTICE in ai_text and "文化意象" in ai_text
    assert win.result_page.findChild(QLabel, "primaryName").text() == f"第{expected.primary.number}卦  {expected.primary.name}"
    assert win.result_page.findChild(QLabel, "judgmentText").text() == f"卦辞：{expected.primary.judgment}"

    state["mode"] = "401"
    win.result_page.online_button.click()
    qtbot.waitUntil(lambda: "鉴权失败" in win.result_page.status_label.text(), timeout=5000)
    assert win.result_page.online_card.isVisible() is False
    assert win.result_page.findChild(QLabel, "judgmentText").text() == f"卦辞：{expected.primary.judgment}"


def test_disabled_online_hides_ai_controls(window) -> None:
    win, _settings, _secrets, state = window
    win.cast_page.seed_input.setText("42")
    win.cast_page.cast_button.click()
    assert win.result_page.online_button.isEnabled() is False
    assert state["calls"] == 0
