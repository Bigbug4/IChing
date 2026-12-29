# -*- coding: utf-8 -*-
"""桌面音频与朗读 UI 冒烟测试（不实际发声，验证接线与降级）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from iching.services.app_service import AppService, CastRequest
from iching.services.export import ExportService
from iching.services.history import HistoryRepository
from iching.services.learning import LearningService, LearningStore
from iching.services.settings import SettingsService
from iching.ui.audio.audio_manager import AUDIO_EVENTS, AudioManager, describe_audio_state
from iching.ui.main_window import MainWindow

pytestmark = pytest.mark.usefixtures("qapp")


@pytest.fixture()
def window(service: AppService, tmp_path: Path) -> MainWindow:
    return MainWindow(
        service,
        history=HistoryRepository(tmp_path / "iching.db"),
        export_service=ExportService(tmp_path / "导出"),
        settings=SettingsService(tmp_path / "config.ini"),
        learning=LearningService(
            service.bundle.catalog,
            store=LearningStore(tmp_path / "learning.db"),
            content_version=service.content_version,
        ),
    )


def test_timeline_events_match_animation_constants() -> None:
    audio = AudioManager(SettingsService())
    try:
        assert len(AUDIO_EVENTS) == 14
        assert AUDIO_EVENTS[0] == (0, "intro")
        assert AUDIO_EVENTS[-1][0] == 9480 and AUDIO_EVENTS[-1][1] == "complete"
        static = audio.play_timeline([7, 7, 7, 8, 8, 7])  # seed 42 静卦
        assert all(name != "line_moving" for _, name in static)
        moving = audio.play_timeline([9, 7, 7, 8, 8, 7])  # 初爻动
        assert any(name == "line_moving" for _, name in moving)
        assert isinstance(describe_audio_state(audio), str)
    finally:
        audio.close()


def test_speak_button_and_settings_wiring(window: MainWindow, qtbot, monkeypatch) -> None:
    qtbot.addWidget(window)
    window.show()
    calls: list[dict] = []
    monkeypatch.setattr(window.audio, "speak_script", lambda script: (calls.append(script), True)[1])
    monkeypatch.setattr(window.audio, "stop_speech", lambda: calls.append({"stop": True}))

    reading = window.service.cast(CastRequest(method="coins3", seed_text="42"))
    window.result_page.set_reading(reading)
    calls.clear()
    assert window.result_page.speak_button.text() == "朗读解读"
    window.result_page.toggle_speech()
    assert calls[0]["title"] == "第26卦 山天大畜"
    assert window.result_page.speak_button.text() == "停止朗读"
    window.result_page.toggle_speech()
    assert calls[-1] == {"stop": True}
    assert window.result_page.speak_button.text() == "朗读解读"

    # 设置页音频控件写入配置并触发刷新
    page = window.settings_page
    assert page.sound_enabled_check.isChecked() is True
    page.sound_enabled_check.setChecked(False)
    assert window.settings.sound_enabled is False
    page.speech_rate_slider.setValue(120)
    assert window.settings.speech_rate == 1.2
    page.sound_enabled_check.setChecked(True)
    assert window.settings.sound_enabled is True
