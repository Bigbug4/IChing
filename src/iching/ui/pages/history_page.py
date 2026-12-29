# -*- coding: utf-8 -*-
"""历史页与收藏页：搜索筛选、快照详情、收藏切换、删除与批量导出。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...services.app_service import CATEGORY_ORDER, AppService
from ...services.export import ExportService
from ...services.history import HistoryRepository, HistoryStoreError
from ...services.settings import SettingsService
from .result_page import ResultPage

class HistoryPage(QWidget):
    """历史记录主视图；收藏页以 favorite_only_mode=True 复用。"""

    changed = Signal()

    def __init__(
        self,
        app_service: AppService,
        history: HistoryRepository,
        export_service: ExportService,
        settings: SettingsService,
        *,
        favorite_only_mode: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.history = history
        self.export_service = export_service
        self.settings = settings
        self.favorite_only_mode = favorite_only_mode
        self._current_id: Optional[str] = None
        self._summaries: tuple = ()
        self._build_ui(app_service)
        self.refresh()

    def _build_ui(self, app_service: AppService) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 10)
        root.setSpacing(10)

        title = QLabel("收藏" if self.favorite_only_mode else "历史记录", self)
        title.setObjectName("Title")
        root.addWidget(title)

        filter_row = QHBoxLayout()
        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("historySearch")
        self.search_input.setPlaceholderText("搜索关注问题或卦名")
        self.search_input.textChanged.connect(self.refresh)
        self.category_combo = QComboBox(self)
        self.category_combo.setObjectName("historyCategoryCombo")
        self.category_combo.addItem("全部分类", "all")
        for key, label in CATEGORY_ORDER:
            self.category_combo.addItem(label, key)
        self.category_combo.currentIndexChanged.connect(self.refresh)
        self.favorites_check = QCheckBox("仅看收藏", self)
        self.favorites_check.setObjectName("favoritesOnlyCheck")
        self.favorites_check.setChecked(self.favorite_only_mode)
        if self.favorite_only_mode:
            self.favorites_check.setEnabled(False)
        else:
            self.favorites_check.stateChanged.connect(self.refresh)
        refresh_button = QPushButton("刷新", self)
        refresh_button.clicked.connect(self.refresh)
        filter_row.addWidget(self.search_input, 1)
        filter_row.addWidget(self.category_combo)
        filter_row.addWidget(self.favorites_check)
        refresh_button.setObjectName("historyRefreshButton")
        filter_row.addWidget(refresh_button)
        root.addLayout(filter_row)

        action_row = QHBoxLayout()
        self.favorite_button = QPushButton("☆ 收藏", self)
        self.favorite_button.setObjectName("historyFavoriteButton")
        self.favorite_button.clicked.connect(self._on_favorite_current)
        self.export_button = QPushButton("导出选中 ▾", self)
        self.export_button.setObjectName("historyExportButton")
        menu = QMenu(self.export_button)
        for fmt, label in (("md", "Markdown (.md)"), ("html", "网页 (.html)"), ("json", "结构化 (.json)")):
            menu.addAction(label, lambda f=fmt: self._on_export_selected(f))
        self.export_button.setMenu(menu)
        self.delete_button = QPushButton("删除选中", self)
        self.delete_button.setObjectName("historyDeleteButton")
        self.delete_button.clicked.connect(self._on_delete_selected)
        self.clear_button = QPushButton("清空历史", self)
        self.clear_button.setObjectName("historyClearButton")
        self.clear_button.clicked.connect(self._on_clear_all)
        self.status_label = QLabel("", self)
        self.status_label.setObjectName("historyStatus")
        action_row.addWidget(self.favorite_button)
        action_row.addWidget(self.export_button)
        action_row.addWidget(self.delete_button)
        action_row.addWidget(self.clear_button)
        action_row.addWidget(self.status_label, 1)
        root.addLayout(action_row)

        body = QHBoxLayout()
        body.setSpacing(12)
        self.list_widget = QListWidget(self)
        self.list_widget.setObjectName("historyList")
        self.list_widget.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.list_widget.setMinimumWidth(380)
        self.list_widget.currentItemChanged.connect(self._on_selection_changed)
        body.addWidget(self.list_widget, 0)

        self.detail = ResultPage(app_service, self)
        self.detail.setObjectName("historyDetail")
        self.detail.set_action_visible(False)
        self.detail.set_compact(True)
        body.addWidget(self.detail, 1)
        root.addLayout(body, 1)

    def refresh(self) -> None:
        """按当前筛选条件重载列表，尽量保持原选中项。"""
        try:
            summaries = self.history.list(
                search=self.search_input.text(),
                category=self.category_combo.currentData(),
                favorite_only=self.favorites_check.isChecked(),
            )
        except HistoryStoreError as exc:
            self.status_label.setText(str(exc))
            return
        self._summaries = summaries
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for s in summaries:
            question = (s.question or "（未填写）").replace("\n", " ")[:28]
            label = (
                f"{s.created_at[5:16]}｜{question}｜{s.primary_name}"
                f"{'→' + s.changed_name if s.changed_name else ''}"
                f"｜{'★' if s.favorite else ''}"
            )
            item = QListWidgetItem(label, self.list_widget)
            item.setData(Qt.ItemDataRole.UserRole, s.id)
        self.list_widget.blockSignals(False)
        self.status_label.setText(f"共 {len(summaries)} 条")
        if summaries:
            row = next((i for i, s in enumerate(summaries) if s.id == self._current_id), 0)
            self.list_widget.setCurrentRow(row)
        else:
            self._current_id = None
            self.detail.clear()
        self._on_selection_changed()

    def _selected_ids(self) -> list[str]:
        return [
            str(item.data(Qt.ItemDataRole.UserRole))
            for item in self.list_widget.selectedItems()
        ]

    def _on_selection_changed(self) -> None:
        item = self.list_widget.currentItem()
        if item is None:
            self.favorite_button.setText("☆ 收藏")
            return
        record_id = str(item.data(Qt.ItemDataRole.UserRole))
        self._current_id = record_id
        try:
            reading = self.history.get_reading(record_id)
        except HistoryStoreError as exc:
            self.status_label.setText(str(exc))
            return
        if reading is not None:
            favorite = next((s.favorite for s in self._summaries if s.id == record_id), False)
            self.detail.set_reading(reading, record_id=record_id, favorite=favorite)
            self.favorite_button.setText("★ 取消收藏" if favorite else "☆ 收藏")

    def _on_favorite_current(self) -> None:
        if not self._current_id:
            return
        try:
            self.history.toggle_favorite(self._current_id)
        except HistoryStoreError as exc:
            self.status_label.setText(str(exc))
            return
        self.refresh()
        self.changed.emit()

    def _on_export_selected(self, fmt: str) -> None:
        ids = self._selected_ids()
        if not ids:
            self.status_label.setText("请先选择要导出的记录")
            return
        out_dir = self.settings.export_dir or None
        count = 0
        for record_id in ids:
            reading = self.history.get_reading(record_id)
            if reading is None:
                continue
            try:
                self.export_service.export(reading, fmt, output_dir=Path(out_dir) if out_dir else None)
                count += 1
            except OSError as exc:
                self.status_label.setText(str(exc))
                return
        self.status_label.setText(f"已导出 {count} 条 {fmt.upper()} 文件")

    def _on_delete_selected(self) -> None:
        ids = self._selected_ids()
        if not ids:
            self.status_label.setText("请先选择要删除的记录")
            return
        answer = QMessageBox.question(
            self, "确认删除", f"确定删除选中的 {len(ids)} 条历史记录？此操作不可撤销。"
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        for record_id in ids:
            self.history.delete(record_id)
        self.refresh()
        self.changed.emit()
        self.status_label.setText(f"已删除 {len(ids)} 条")

    def _on_clear_all(self) -> None:
        answer = QMessageBox.question(
            self, "确认清空", "确定清空全部历史记录？此操作不可撤销。"
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.history.clear_all()
        self.refresh()
        self.changed.emit()
        self.status_label.setText("历史已清空")


class FavoritesPage(HistoryPage):
    """收藏筛选视图，按收藏时间倒序展示。"""

    def __init__(
        self,
        app_service: AppService,
        history: HistoryRepository,
        export_service: ExportService,
        settings: SettingsService,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(
            app_service, history, export_service, settings,
            favorite_only_mode=True, parent=parent,
        )
