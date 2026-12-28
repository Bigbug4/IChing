# -*- coding: utf-8 -*-
"""阶段 6 易经学习模块 offscreen 冒烟与正交性测试。"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from PySide6.QtWidgets import QGroupBox, QLabel, QMessageBox, QPushButton

from iching.services.app_service import AppService
from iching.services.export import ExportService
from iching.services.history import HistoryRepository
from iching.services.learning import LEARNING_DISCLAIMER, LearningService, LearningStore
from iching.services.settings import SettingsService
from iching.ui.main_window import MainWindow

pytestmark = pytest.mark.usefixtures("qapp")
ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN = {"casting", "rule_engine", "reading"}


@pytest.fixture()
def window(app_service: AppService, tmp_path: Path) -> MainWindow:
    svc = LearningService(
        app_service.bundle.catalog,
        store=LearningStore(tmp_path / "learning.db"),
        content_version=app_service.content_version,
    )
    win = MainWindow(
        app_service,
        history=HistoryRepository(tmp_path / "iching.db"),
        export_service=ExportService(tmp_path / "导出"),
        settings=SettingsService(tmp_path / "config.ini"),
        learning=svc,
    )
    win.show()
    return win


@pytest.fixture()
def app_service() -> AppService:
    return AppService()


def _all_detail_text(window: MainWindow) -> str:
    return "\n".join(
        child.text() for child in window.learning_page.reader_view.detail_host.findChildren(QLabel)
    )


def test_learning_navigation_and_disclaimer(window: MainWindow) -> None:
    assert len(window.nav_buttons) == 6
    assert window.nav_buttons[5].text() == "易经学习"
    window.nav_buttons[5].click()
    assert window.stack.currentWidget() is window.learning_page
    assert any(
        LEARNING_DISCLAIMER in lbl.text()
        for lbl in window.learning_page.findChildren(QLabel)
    )
    for idx in range(4):
        window.learning_page.switch_sub_page(idx)
        assert window.learning_page.stack.currentIndex() == idx


def test_reader_search_bookmark_note_and_relations(window: MainWindow) -> None:
    reader = window.learning_page.reader_view
    reader.search_input.setText("地泽临")
    assert reader.list_widget.count() == 1
    assert "第19卦" in reader.list_widget.item(0).text()
    detail_text = _all_detail_text(window)
    headings = [box.title() for box in reader.detail_host.findChildren(QGroupBox)]
    assert any("经文" in h for h in headings) and any("白话与象传" in h for h in headings)
    assert any("非经文原义" in h for h in headings)
    assert "非经文原义" in detail_text and "六十四卦.md" in detail_text
    assert reader._current_key == "000011"

    reader.bookmark_button.click()
    assert "取消书签" in reader.bookmark_button.text()
    reader.note_input.setPlainText("临卦阅读笔记")
    reader.save_note_button.click()
    assert "笔记已保存" in reader.note_status.text()
    assert "临卦阅读笔记" in _all_detail_text(window)
    assert window.learning.store.is_bookmarked("000011")

    # 关系图谱与跳转
    rel = window.learning_page.relations_view
    rel.select_hexagram("111111")
    assert rel.cards["cuo"][1].text().endswith("坤为地")
    cuo_box = next(
        box for box in rel.findChildren(QGroupBox) if "错卦" in box.title()
    )
    jump = next(btn for btn in cuo_box.findChildren(QPushButton) if "阅读器" in btn.text())
    jump.click()
    assert window.learning_page.stack.currentIndex() == 1
    assert reader._current_key == "000000"


def test_quiz_flow_and_persistence(window: MainWindow, tmp_path: Path) -> None:
    quiz = window.learning_page.quiz_view
    quiz.limit_spin.setValue(5)
    quiz.start_button.click()
    assert len(quiz._questions) == 5
    q = quiz._questions[0]
    correct_radio = next(r for r in quiz.radio_group if r.text() == q.answer)
    correct_radio.setChecked(True)
    quiz.submit_button.click()
    assert "正确" in quiz.feedback_label.text()
    assert window.learning.stats().total_attempts == 1
    assert window.learning.stats().correct_attempts == 1

    # 重启后书签/笔记/答题持久化
    restarted = MainWindow(
        AppService(),
        history=HistoryRepository(tmp_path / "iching.db"),
        export_service=ExportService(tmp_path / "导出"),
        settings=SettingsService(tmp_path / "config.ini"),
        learning=LearningService(
            window.service.bundle.catalog,
            store=LearningStore(tmp_path / "learning.db"),
            content_version=window.service.content_version,
        ),
    )
    assert restarted.learning.stats().total_attempts == 1
    assert restarted.learning.stats().read_hexagrams >= 1


def test_result_page_jumps_to_learning_without_writing_history(window: MainWindow) -> None:
    window.cast_page.seed_input.setText("20261225")
    window.cast_page.cast_button.click()
    key = window.result_page._reading.primary.key
    window.result_page.learn_button.click()
    assert window.stack.currentWidget() is window.learning_page
    assert window.learning_page.stack.currentIndex() == 1
    assert window.learning_page.reader_view._current_key == key
    assert window.history.list() == ()


def test_settings_can_clear_learning_data(window: MainWindow, monkeypatch) -> None:  # noqa: ANN001
    window.learning.store.mark_read("111111", window.service.content_version)
    window.learning.toggle_bookmark("111111")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **kw: QMessageBox.StandardButton.Yes)
    window.switch_to(4)
    window.settings_page.clear_learning_button.click()
    assert window.learning.stats().read_hexagrams == 0
    assert window.learning.stats().bookmarks == 0


@pytest.mark.parametrize("path", sorted((ROOT / "src" / "iching" / "ui" / "pages" / "learning").glob("*.py")))
def test_learning_ui_does_not_import_divination_core(path: Path) -> None:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            parts = (node.module or "").split(".")
            assert not (node.level >= 2 and any(f in parts for f in FORBIDDEN)), path
        elif isinstance(node, ast.Import):
            for alias in node.names:
                assert not any(f in alias.name.split(".") for f in FORBIDDEN), path
