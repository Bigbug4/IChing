# -*- coding: utf-8 -*-
"""主窗口与首启免责对话框（阶段 2：起卦 / 结果两个页面）。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from pathlib import Path

from ..core.models import Reading
from ..services.app_service import APP_VERSION, DISCLAIMER_TEXT, FOOTER_TEXT, AppService
from ..services.export import ExportService
from ..services.history import HistoryRepository, HistoryStoreError
from ..services.learning import LearningService
from ..services.online import OnlineConfig, OnlineEnhancer
from ..services.secrets_store import SecretStore, SecretStoreError
from ..services.settings import SettingsService
from .audio.audio_manager import AudioManager
from .pages.cast_page import CastPage
from .pages.history_page import FavoritesPage, HistoryPage
from .pages.learning import LearningPage
from .pages.result_page import ResultPage
from .pages.settings_page import SettingsPage
from .theme import STYLESHEET, app_icon
from .widgets.online_worker import OnlineWorker


class DisclaimerDialog(QDialog):
    """首启必须确认的合规免责弹窗。"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("使用前请阅读")
        self.setMinimumWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)
        heading = QLabel("IChing 易学助手 · 文化学习与自我反思工具", self)
        heading.setObjectName("Title")
        layout.addWidget(heading)
        body = QLabel(DISCLAIMER_TEXT, self)
        body.setWordWrap(True)
        body.setObjectName("disclaimerBody")
        layout.addWidget(body)
        buttons = QDialogButtonBox(self)
        buttons.setObjectName("disclaimerButtons")
        self.accept_button = buttons.addButton("我已了解", QDialogButtonBox.ButtonRole.AcceptRole)
        self.reject_button = buttons.addButton("退出", QDialogButtonBox.ButtonRole.RejectRole)
        layout.addWidget(buttons)
        self.accept_button.clicked.connect(self.accept)
        self.reject_button.clicked.connect(self.reject)


class MainWindow(QMainWindow):
    """应用主窗口：自绘导航栏 + 页面栈，服务由构造参数注入以便测试隔离。"""

    def __init__(
        self,
        service: AppService,
        *,
        history: Optional[HistoryRepository] = None,
        export_service: Optional[ExportService] = None,
        settings: Optional[SettingsService] = None,
        learning: Optional[LearningService] = None,
        secrets: Optional[SecretStore] = None,
        online: Optional[OnlineEnhancer] = None,
        audio: Optional[AudioManager] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.history = history if history is not None else HistoryRepository()
        self.export_service = export_service if export_service is not None else ExportService()
        self.settings = settings if settings is not None else SettingsService()
        self.audio = audio if audio is not None else AudioManager(self.settings)
        self.learning = (
            learning if learning is not None
            else LearningService(service.bundle.catalog, content_version=service.content_version)
        )
        if secrets is not None:
            self.secrets: Optional[SecretStore] = secrets
        else:
            try:
                self.secrets = SecretStore()
            except SecretStoreError:
                from ..services.secrets_store import UnavailableSecretBackend
                self.secrets = SecretStore(backend=UnavailableSecretBackend())
        base_online = online if online is not None else OnlineEnhancer(
            OnlineConfig(api_key_ref=self.settings.online_api_key_ref), self.secrets
        )
        self.online = base_online.with_config(self._current_online_config())
        self._online_worker: Optional[OnlineWorker] = None
        self._online_test_worker: Optional[OnlineWorker] = None
        self.setWindowTitle(f"IChing 易学助手 v{APP_VERSION} · 文化学习与自我反思")
        self.setWindowIcon(app_icon())
        self.resize(1060, 740)
        self.setMinimumSize(920, 620)

        central = QWidget(self)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        nav = QFrame(central)
        nav.setObjectName("NavBar")
        nav_layout = QHBoxLayout(nav)
        nav.setMinimumHeight(44)
        nav_layout.setContentsMargins(14, 4, 16, 4)
        nav_layout.setSpacing(4)
        version = QLabel("IChing 易学助手", nav)
        version.setObjectName("Title")
        version.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        version.setStyleSheet("font-size: 15px; margin-right: 12px;")
        nav_layout.addWidget(version)
        self.nav_buttons: list[QPushButton] = []
        nav_layout.addStretch(1)
        root.addWidget(nav)

        self.stack = QStackedWidget(central)
        self.stack.setObjectName("mainStack")
        self.cast_page = CastPage(service, self.stack, audio=self.audio)
        self.result_page = ResultPage(service, self.stack, audio=self.audio)
        self.history_page = HistoryPage(
            service, self.history, self.export_service, self.settings
        )
        self.favorites_page = FavoritesPage(
            service, self.history, self.export_service, self.settings
        )
        self.settings_page = SettingsPage(
            service, self.history, self.export_service, self.settings, learning=self.learning,
            secrets=self.secrets, online_enhancer=self.online, audio=self.audio,
        )
        self.learning_page = LearningPage(self.learning, self.stack, audio=self.audio)
        root.addWidget(self.stack, 1)

        self.add_page("推演", self.cast_page)
        self.add_page("解读结果", self.result_page)
        self.add_page("历史", self.history_page)
        self.add_page("收藏", self.favorites_page)
        self.add_page("设置", self.settings_page)
        self.add_page("易经学习", self.learning_page)
        self.learning_index = 5

        footer = QLabel(FOOTER_TEXT, central)
        footer.setObjectName("FooterDisclaimer")
        footer.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        root.addWidget(footer)
        self.setCentralWidget(central)
        self.setStyleSheet(STYLESHEET)
        self._sync_cast_defaults()

        self.cast_page.casted.connect(self._on_casted)
        self.result_page.back_button.clicked.connect(lambda: self.switch_to(0))
        self.result_page.save_requested.connect(self._on_save_reading)
        self.result_page.favorite_requested.connect(self._on_favorite_reading)
        self.result_page.export_requested.connect(self._on_export_reading)
        self.result_page.open_in_learning.connect(self._on_open_in_learning)
        self.history_page.changed.connect(self._on_data_changed)
        self.favorites_page.changed.connect(self._on_data_changed)
        self.settings_page.defaults_changed.connect(self._on_settings_changed)
        self.settings_page.online_settings_changed.connect(self._on_online_settings_changed)
        self.settings_page.online_test_requested.connect(self._on_online_test_requested)
        self.settings_page.audio_settings_changed.connect(self.audio.refresh_settings)
        self.result_page.online_enhance_requested.connect(self._on_online_enhance_requested)
        self.result_page.online_cancel_requested.connect(self._on_online_cancel_requested)
        self.result_page.set_online_available(self._online_ready())
        if self.history.corrupt_backup:
            self.result_page.set_status(f"历史库损坏，已备份至 {self.history.corrupt_backup} 并重建")

    def add_page(self, title: str, widget: QWidget) -> None:
        """注册一个导航页，返回其索引；后续学习模块直接调用本方法扩展。"""
        index = self.stack.addWidget(widget)
        button = QPushButton(title, self)
        button.setObjectName("NavButton")
        button.setCheckable(True)
        button.clicked.connect(lambda: self.switch_to(index))
        nav_bar = self.findChild(QFrame, "NavBar")
        layout = nav_bar.layout()
        layout.insertWidget(layout.count() - 1, button)
        self.nav_buttons.append(button)
        if index == 0:
            self.switch_to(0)
        return index

    def switch_to(self, index: int) -> None:
        if not 0 <= index < self.stack.count():
            return
        # 切页即停止朗读，保证同一时刻只有一处出声
        for attr in ("result_page", "learning_page"):
            page = getattr(self, attr, None)
            if page is not None:
                for view_attr in ("basics_view", "reader_view"):
                    view = getattr(page, view_attr, None)
                    if view is not None:
                        view.stop_speech()
                if hasattr(page, "stop_speech"):
                    page.stop_speech()
        self.stack.setCurrentIndex(index)
        for i, button in enumerate(self.nav_buttons):
            button.setChecked(i == index)

    def _sync_cast_defaults(self) -> None:
        for combo, value in (
            (self.cast_page.method_combo, self.settings.default_method),
            (self.cast_page.rule_combo, self.settings.default_rule),
            (self.cast_page.category_combo, self.settings.default_category),
        ):
            idx = combo.findData(value)
            if idx >= 0:
                combo.setCurrentIndex(idx)

    def _on_casted(self, reading: Reading) -> None:
        self._cancel_online_worker()
        self.result_page.set_online_running(False)
        self.result_page.set_reading(reading)
        self.switch_to(1)

    def _on_save_reading(self, reading: Reading) -> None:
        try:
            record_id = self.history.save(reading, APP_VERSION)
        except HistoryStoreError as exc:
            self.result_page.set_status(str(exc))
            return
        self.result_page.set_record_state(record_id, False)
        self.result_page.set_status("已保存到历史")
        self._on_data_changed()

    def _on_favorite_reading(self) -> None:
        if self.result_page._reading is None:
            return
        try:
            if self.result_page._record_id is None:
                record_id = self.history.save(self.result_page._reading, APP_VERSION)
            else:
                record_id = self.result_page._record_id
            favorite = self.history.toggle_favorite(record_id)
        except HistoryStoreError as exc:
            self.result_page.set_status(str(exc))
            return
        self.result_page.set_record_state(record_id, favorite)
        self.result_page.set_status("已收藏" if favorite else "已取消收藏")
        self._on_data_changed()

    def _on_export_reading(self, fmt: str) -> None:
        if self.result_page._reading is None:
            return
        out_dir = Path(self.settings.export_dir) if self.settings.export_dir else None
        try:
            path = self.export_service.export(self.result_page._reading, fmt, output_dir=out_dir)
        except OSError as exc:
            self.result_page.set_status(str(exc))
            return
        self.result_page.set_status(f"已导出：{path}")

    def _on_open_in_learning(self, hex_key: str) -> None:
        """占卜结果页 → 学习阅读器的单向跳转，不写历史、不改解读。"""
        self.learning_page.open_hexagram(hex_key)
        self.switch_to(self.learning_index)

    def _on_data_changed(self) -> None:
        self.history_page.refresh()
        self.favorites_page.refresh()
        self.settings_page.refresh()

    def _on_settings_changed(self) -> None:
        self._sync_cast_defaults()
        self.history_page.refresh()
        self.favorites_page.refresh()
        self.learning_page.refresh()

    # ---- 阶段 7：在线增强（离线优先，可失败可取消） ----

    def _current_online_config(self) -> OnlineConfig:
        return OnlineConfig(
            enabled=self.settings.online_enabled,
            endpoint=self.settings.online_endpoint,
            model=self.settings.online_model,
            api_key_ref=self.settings.online_api_key_ref,
            total_timeout=self.settings.online_total_timeout,
        )

    def _online_ready(self) -> bool:
        cfg = self._current_online_config()
        return bool(cfg.enabled and cfg.endpoint and cfg.model)

    def _on_online_settings_changed(self) -> None:
        self.online = self.online.with_config(self._current_online_config())
        self.result_page.set_online_available(self._online_ready())

    def _cancel_online_worker(self) -> None:
        if self._online_worker is not None:
            self._online_worker.cancel()
            self._online_worker = None

    def _on_online_enhance_requested(self) -> None:
        reading = self.result_page._reading
        if reading is None or not self._online_ready():
            return
        self._cancel_online_worker()
        worker = OnlineWorker(self.online, reading=reading, parent=self)
        self._online_worker = worker
        worker.outcome_ready.connect(self.result_page.set_online_outcome)
        worker.finished.connect(self._cleanup_online_worker)
        self.result_page.set_online_running(True)
        worker.start()

    def _cleanup_online_worker(self) -> None:
        worker = self.sender()
        if worker is self._online_worker:
            self._online_worker = None
        if worker is not None:
            worker.deleteLater()

    def _on_online_cancel_requested(self) -> None:
        if self._online_worker is not None:
            self._online_worker.cancel()

    def _on_online_test_requested(self) -> None:
        if not self._online_ready():
            self.settings_page.set_online_test_status("请先启用并填写服务端点、模型后保存")
            return
        if self._online_test_worker is not None:
            self._online_test_worker.cancel()
        worker = OnlineWorker(self.online, connection_test=True, parent=self)
        self._online_test_worker = worker
        self.settings_page.set_online_test_status("正在测试连接…")
        worker.outcome_ready.connect(self._on_online_test_outcome)
        worker.finished.connect(self._cleanup_online_test_worker)
        worker.start()

    def _on_online_test_outcome(self, outcome: object) -> None:
        from ..services.online import EnhanceOutcome
        assert isinstance(outcome, EnhanceOutcome)
        text = "连接成功，在线增强可用" if outcome.ok else outcome.error_message
        self.settings_page.set_online_test_status(text)

    def _cleanup_online_test_worker(self) -> None:
        worker = self.sender()
        if worker is self._online_test_worker:
            self._online_test_worker = None
        if worker is not None:
            worker.deleteLater()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._cancel_online_worker()
        self.audio.close()
        super().closeEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802
        self._cancel_online_worker()
        self.audio.close()
        super().closeEvent(event)
