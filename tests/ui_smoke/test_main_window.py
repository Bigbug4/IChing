# -*- coding: utf-8 -*-
"""阶段 2 GUI 冒烟：首启免责、起卦→结果一致性、分类切换、错误路径与离线约束。"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from PySide6.QtWidgets import QComboBox, QLabel

from iching.core.models import Reading
from iching.services.app_service import (
    CATEGORY_ORDER,
    DISCLAIMER_TEXT,
    FOOTER_TEXT,
    AppService,
    CastRequest,
)
from iching.services.export import ExportService
from iching.services.history import HistoryRepository
from iching.services.learning import LearningService, LearningStore
from iching.services.settings import SettingsService
from iching.ui.main_window import DisclaimerDialog, MainWindow
from iching.ui.widgets.hexagram_view import hexagram_symbol

pytestmark = pytest.mark.usefixtures("qapp")


@pytest.fixture()
def service() -> AppService:
    return AppService()


@pytest.fixture()
def window(service: AppService, tmp_path: Path) -> MainWindow:
    win = MainWindow(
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
    return win


def test_disclaimer_dialog_text_and_buttons() -> None:
    dialog = DisclaimerDialog()
    body = dialog.findChild(QLabel, "disclaimerBody")
    assert body is not None and body.text() == DISCLAIMER_TEXT
    assert "我已了解" in dialog.accept_button.text()
    assert "退出" in dialog.reject_button.text()
    dialog.accept_button.click()
    assert dialog.result() == DisclaimerDialog.DialogCode.Accepted


def test_cast_with_fixed_seed_matches_engine(window: MainWindow, service: AppService, qtbot) -> None:
    qtbot.addWidget(window)
    window.show()
    window.cast_page.question_input.setText("项目推进节奏")
    window.cast_page.seed_input.setText("20261225")
    window.cast_page.cast_button.click()

    expected: Reading = service.cast(
        CastRequest(question="项目推进节奏", category="general", seed_text="20261225")
    )
    assert window.stack.currentWidget() is window.result_page
    assert window.result_page.findChild(QLabel, "primaryName").text() == (
        f"第{expected.primary.number}卦  {expected.primary.name}"
    )
    assert window.result_page.findChild(QLabel, "ruleText").text() == (
        f"{expected.trace[0].moving_count} 爻动 → {expected.trace[0].rule_text}"
    )
    assert window.result_page.findChild(QLabel, "judgmentText").text() == (
        f"卦辞：{expected.primary.judgment}"
    )
    focus_labels = [
        lbl.text() for lbl in window.result_page.findChildren(QLabel, "focusText")
    ]
    assert focus_labels == [
        f"{'【主】' if item.primary else '【辅】'}{item.label}：{item.text}"
        for item in expected.focus_texts
    ]
    assert expected.casting.seed == 20261225
    assert "可复现模式" in window.result_page.meta_label.text()
    assert window.findChild(QLabel, "FooterDisclaimer").text() == FOOTER_TEXT


def test_category_switch_updates_analysis(window: MainWindow, service: AppService) -> None:
    window.cast_page.seed_input.setText("42")
    window.cast_page.cast_button.click()
    reading: Reading = service.cast(CastRequest(seed_text="42"))
    combo = window.result_page.findChild(QComboBox, "analysisCategoryCombo")
    assert combo is not None
    for key, _ in CATEGORY_ORDER:
        idx = combo.findData(key)
        assert idx >= 0
        combo.setCurrentIndex(idx)
        expected = service.with_category(reading, key).analysis
        title = window.result_page.findChild(QLabel, "analysisTitle")
        assert title is not None and title.text() == expected["title"]  # type: ignore[index]


def test_invalid_seed_shows_error_and_stays_on_cast_page(window: MainWindow, service: AppService) -> None:
    window.cast_page.seed_input.setText("abc")
    window.cast_page.cast_button.click()
    assert window.stack.currentWidget() is window.cast_page
    assert "非负整数" in window.cast_page.error_label.text()
    assert window.cast_page.question_input.maxLength() == 200
    with pytest.raises(ValueError, match="200"):
        service.validate_request(CastRequest(question="x" * 201))


def test_unicode_hexagram_symbols_follow_king_wen_order() -> None:
    assert hexagram_symbol(1) == "䷀"  # 乾
    assert hexagram_symbol(2) == "䷁"  # 坤
    assert hexagram_symbol(6) == "䷅"  # 讼
    assert hexagram_symbol(19) == "䷒"  # 临
    with pytest.raises(ValueError):
        hexagram_symbol(65)


def test_app_icon_is_multisize_ico() -> None:
    from iching.ui.theme import app_icon

    icon = app_icon()
    assert icon.isNull() is False
    sizes = {(s.width(), s.height()) for s in icon.availableSizes()}
    assert {(16, 16), (32, 32), (64, 64), (256, 256)}.issubset(sizes)
    ico = Path(__file__).resolve().parents[2] / "src" / "iching" / "ui" / "resources" / "iching.ico"
    assert ico.read_bytes()[:4] == b"\x00\x00\x01\x00"


def test_network_imports_are_confined_to_online_service() -> None:
    """阶段 7：仅 services/online.py 允许网络库；core / ui / 其余服务保持离线纯净。"""
    forbidden = {"socket", "urllib", "http", "httpx", "requests"}
    root = Path(__file__).resolve().parents[2] / "src" / "iching"
    for folder in ("core", "ui", "services"):
        for path in (root / folder).rglob("*.py"):
            rel = path.relative_to(root).as_posix()
            if rel == "services/online.py":
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert alias.name.split(".")[0] not in forbidden, path
                elif isinstance(node, ast.ImportFrom) and node.module:
                    assert node.module.split(".")[0] not in forbidden, path
    assert "urllib.request" in (root / "services" / "online.py").read_text(encoding="utf-8")
