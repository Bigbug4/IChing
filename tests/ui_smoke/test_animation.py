# -*- coding: utf-8 -*-
"""起卦动画冒烟：画面只呈现已算好的 Reading，跳过/结束不改变卦象。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel

from iching.core.models import LineValue
from iching.services.app_service import AppService, CastRequest
from iching.services.export import ExportService
from iching.services.history import HistoryRepository
from iching.services.learning import LearningService, LearningStore
from iching.services.settings import SettingsService
from iching.ui.main_window import MainWindow
from iching.ui.widgets.casting_animation import (
    FINISH_MS, INTRO_MS, TOSS_MS, CastingAnimationDialog, _coin_faces,
)

pytestmark = pytest.mark.usefixtures("qapp")


@pytest.fixture()
def window(tmp_path: Path) -> MainWindow:
    service = AppService()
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


class _FixedClock:
    def __init__(self, ms: int) -> None:
        self.ms = ms

    def isValid(self) -> bool:
        return True

    def start(self) -> None:
        return None

    def elapsed(self) -> int:
        return self.ms


def test_coin_faces_reproduce_line_values() -> None:
    for value in LineValue:
        faces = _coin_faces(value)
        assert len(faces) == 3
        assert sum(faces) == int(value)


def test_animation_dialog_preserves_reading_and_can_skip(qtbot) -> None:
    reading = AppService().cast(CastRequest(question="动画自检", seed_text="20261225"))
    dialog = CastingAnimationDialog(reading)
    qtbot.addWidget(dialog)
    assert dialog.total_duration_ms == INTRO_MS + 6 * TOSS_MS + FINISH_MS
    assert dialog.total_duration_ms > 9000
    dialog.show()
    dialog._timer.stop()
    dialog._clock = _FixedClock(INTRO_MS + TOSS_MS * 3)
    assert dialog.current_line == 4
    dialog.repaint()
    dialog.skip()
    assert dialog.result() == CastingAnimationDialog.DialogCode.Accepted
    assert dialog.reading is reading


def test_animation_holds_final_frame_until_user_confirms(qtbot) -> None:
    """终帧不自动跳走，用户可按 Enter / 点击按钮进入结果页。"""
    from PySide6.QtGui import QKeyEvent

    reading = AppService().cast(CastRequest(seed_text="42"))
    dialog = CastingAnimationDialog(reading)
    qtbot.addWidget(dialog)
    dialog.show()
    dialog._timer.stop()
    dialog._clock = _FixedClock(dialog.total_duration_ms + 1500)
    dialog._tick()
    dialog.repaint()
    assert dialog.result() != CastingAnimationDialog.DialogCode.Accepted
    assert dialog.view_button.isVisible()
    assert dialog.skip_button.isHidden()
    assert dialog._timer.interval() == 80
    event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier)
    dialog.keyPressEvent(event)
    assert dialog.result() == CastingAnimationDialog.DialogCode.Accepted
    assert dialog.reading.casting.lines == reading.casting.lines


def test_cast_page_plays_animation_and_shows_identical_result(window, service, monkeypatch) -> None:
    captured: list[CastingAnimationDialog] = []

    def fake_exec(self: CastingAnimationDialog) -> int:
        captured.append(self)
        self.show()
        self.skip()
        return self.result()

    monkeypatch.setattr(CastingAnimationDialog, "exec", fake_exec)
    window.cast_page.animation_enabled = True
    window.cast_page.animation_check.setChecked(True)
    window.cast_page.seed_input.setText("20261225")
    window.cast_page.cast_button.click()

    assert len(captured) == 1
    expected = service.cast(CastRequest(seed_text="20261225"))
    assert captured[0].reading.casting.lines == expected.casting.lines
    assert window.stack.currentWidget() is window.result_page
    assert window.result_page.findChild(QLabel, "primaryName").text() == (
        f"第{expected.primary.number}卦  {expected.primary.name}"
    )


def test_esc_key_skips_animation(qtbot) -> None:
    from PySide6.QtGui import QKeyEvent

    reading = AppService().cast(CastRequest(seed_text="42"))
    dialog = CastingAnimationDialog(reading)
    qtbot.addWidget(dialog)
    dialog.show()
    event = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    dialog.keyPressEvent(event)
    assert dialog.result() == CastingAnimationDialog.DialogCode.Accepted
    assert dialog.skip_button.isHidden() or not dialog._timer.isActive()
