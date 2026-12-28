# -*- coding: utf-8 -*-
"""阶段 3 GUI 冒烟：保存、收藏、历史筛选、导出、删除与设置持久化。"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel, QMessageBox

from iching.services.app_service import AppService, CastRequest, FOOTER_TEXT
from iching.services.export import ExportService
from iching.services.history import HistoryRepository
from iching.services.learning import LearningService, LearningStore
from iching.services.settings import SettingsService
from iching.ui.main_window import MainWindow

pytestmark = pytest.mark.usefixtures("qapp")


def _make_window(service: AppService, tmp_path: Path) -> MainWindow:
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


def _cast_and_save(window: MainWindow, seed: str, question: str) -> None:
    window.cast_page.seed_input.setText(seed)
    window.cast_page.question_input.setText(question)
    window.cast_page.cast_button.click()
    window.result_page.save_button.click()


def test_save_favorite_and_restart_persistence(service: AppService, tmp_path: Path, qtbot) -> None:
    window = _make_window(service, tmp_path)
    qtbot.addWidget(window)
    _cast_and_save(window, "42", "事业推进")
    assert "已保存" in window.result_page.status_label.text()
    assert not window.result_page.save_button.isEnabled()
    assert window.history_page.list_widget.count() == 1
    assert window.history_page.favorites_check.isChecked() is False

    window.result_page.favorite_button.click()
    assert "★" in window.result_page.favorite_button.text()
    assert window.favorites_page.list_widget.count() == 1
    expected = service.cast(CastRequest(question="事业推进", seed_text="42"))
    detail_name = window.history_page.detail.findChild(QLabel, "primaryName")
    assert detail_name is not None and expected.primary.name in detail_name.text()

    window.close()
    restarted = _make_window(service, tmp_path)
    qtbot.addWidget(restarted)
    assert restarted.history_page.list_widget.count() == 1
    assert restarted.favorites_page.list_widget.count() == 1
    assert not restarted.result_page.favorite_button.isEnabled()
    restarted.history_page.list_widget.setCurrentRow(0)
    assert "★" in restarted.history_page.favorite_button.text()
    restarted.history_page.favorite_button.click()
    assert restarted.favorites_page.list_widget.count() == 0


def test_export_from_result_and_history(service: AppService, tmp_path: Path, qtbot) -> None:
    window = _make_window(service, tmp_path)
    qtbot.addWidget(window)
    _cast_and_save(window, "42", "导出测试")

    window.result_page.export_requested.emit("html")
    html_files = list((tmp_path / "导出").glob("*.html"))
    assert len(html_files) == 1
    assert FOOTER_TEXT in html_files[0].read_text(encoding="utf-8")

    window.history_page.list_widget.selectAll()
    window.history_page._on_export_selected("md")
    md_files = list((tmp_path / "导出").glob("*.md"))
    assert len(md_files) == 1
    assert "导出测试" in md_files[0].read_text(encoding="utf-8")


def test_search_and_clear_history(service: AppService, tmp_path: Path, qtbot, monkeypatch) -> None:
    window = _make_window(service, tmp_path)
    qtbot.addWidget(window)
    _cast_and_save(window, "42", "甲事项")
    _cast_and_save(window, "20261225", "乙事项")
    assert window.history_page.list_widget.count() == 2

    window.history_page.search_input.setText("甲")
    assert window.history_page.list_widget.count() == 1
    window.history_page.search_input.setText("")

    monkeypatch.setattr(QMessageBox, "question", lambda *args, **kwargs: QMessageBox.StandardButton.Yes)
    window.history_page.list_widget.selectAll()
    window.history_page.delete_button.click()
    assert window.history_page.list_widget.count() == 0
    _cast_and_save(window, "7", "丙事项")
    window.history_page.clear_button.click()
    assert window.history_page.list_widget.count() == 0
    assert "0 条" in window.settings_page.data_info.text()


def test_settings_defaults_persist(service: AppService, tmp_path: Path, qtbot) -> None:
    window = _make_window(service, tmp_path)
    qtbot.addWidget(window)
    window.settings_page.method_combo.setCurrentIndex(
        window.settings_page.method_combo.findData("random_bits")
    )
    window.settings_page.rule_combo.setCurrentIndex(
        window.settings_page.rule_combo.findData("nanjinhui")
    )
    window.settings_page.category_combo.setCurrentIndex(
        window.settings_page.category_combo.findData("love")
    )
    window.settings_page.export_dir_input.setText(str(tmp_path / "自定义导出"))
    window.settings_page.save_defaults_button.click()

    assert window.cast_page.method_combo.currentData() == "random_bits"
    assert window.cast_page.rule_combo.currentData() == "nanjinhui"
    assert window.cast_page.category_combo.currentData() == "love"

    restarted = _make_window(service, tmp_path)
    qtbot.addWidget(restarted)
    assert restarted.cast_page.method_combo.currentData() == "random_bits"
    assert restarted.cast_page.rule_combo.currentData() == "nanjinhui"
    assert restarted.settings_page.export_dir_input.text() == str(tmp_path / "自定义导出")
