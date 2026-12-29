# -*- coding: utf-8 -*-
"""设置页：默认参数、导出目录、数据管理与关于/免责声明。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ...core.casting import DEFAULT_METHODS
from ...services.app_service import (
    APP_VERSION,
    CATEGORY_ORDER,
    DISCLAIMER_TEXT,
    RULE_ORDER,
    AppService,
)
from ...services.export import ExportService
from ...services.history import HistoryRepository
from ...services.learning import LearningService
from ...services.online import PRIVACY_NOTICE, OnlineConfig, OnlineEnhancer
from ...services.secrets_store import SecretStore, SecretStoreError, mask_secret
from ...services.settings import SettingsService
from ...services.speech_script import speech_preview_script
from ..audio.audio_manager import AudioManager, describe_audio_state


class SettingsPage(QWidget):
    """配置与数据管理；所有写操作经服务层完成。"""

    defaults_changed = Signal()
    online_settings_changed = Signal()
    online_test_requested = Signal()
    audio_settings_changed = Signal()

    def __init__(
        self,
        app_service: AppService,
        history: HistoryRepository,
        export_service: ExportService,
        settings: SettingsService,
        learning: Optional[LearningService] = None,
        *,
        secrets: Optional[SecretStore] = None,
        online_enhancer: Optional[OnlineEnhancer] = None,
        audio: Optional[AudioManager] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.app_service = app_service
        self.history = history
        self.export_service = export_service
        self.settings = settings
        self.learning = learning
        self.secrets = secrets
        self.online_enhancer = online_enhancer
        self.audio = audio
        self._loading_audio = True
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 10)
        root.setSpacing(10)
        title = QLabel("设置", self)
        title.setObjectName("Title")
        root.addWidget(title)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(4, 2, 10, 6)
        layout.setSpacing(14)
        scroll.setWidget(content)

        defaults = QGroupBox("推演默认项", content)
        form = QFormLayout(defaults)
        form.setSpacing(10)
        self.method_combo = QComboBox(defaults)
        self.method_combo.setObjectName("settingsMethodCombo")
        for method_id in ("coins3", "random_bits"):
            self.method_combo.addItem(DEFAULT_METHODS[method_id].display_name, method_id)
        self.rule_combo = QComboBox(defaults)
        self.rule_combo.setObjectName("settingsRuleCombo")
        for rule_id, label in RULE_ORDER:
            if rule_id in self.app_service.bundle.profiles:
                self.rule_combo.addItem(label, rule_id)
        self.category_combo = QComboBox(defaults)
        self.category_combo.setObjectName("settingsCategoryCombo")
        for key, label in CATEGORY_ORDER:
            self.category_combo.addItem(label, key)
        form.addRow("推演方式：", self.method_combo)
        form.addRow("解卦规则：", self.rule_combo)
        form.addRow("关注领域：", self.category_combo)
        btn_row = QHBoxLayout()
        self.save_defaults_button = QPushButton("保存默认项", defaults)
        self.save_defaults_button.setObjectName("settingsSaveButton")
        self.save_defaults_button.clicked.connect(self._on_save_defaults)
        btn_row.addWidget(self.save_defaults_button)
        btn_row.addStretch(1)
        form.addRow("", btn_row)
        layout.addWidget(defaults)

        export_box = QGroupBox("导出目录", content)
        export_row = QHBoxLayout(export_box)
        self.export_dir_input = QLineEdit(export_box)
        self.export_dir_input.setObjectName("settingsExportDir")
        self.export_dir_input.setPlaceholderText("留空则使用默认「文档\\IChing导出」")
        browse = QPushButton("浏览…", export_box)
        browse.clicked.connect(self._on_browse_export_dir)
        export_row.addWidget(self.export_dir_input, 1)
        export_row.addWidget(browse)
        layout.addWidget(export_box)

        online_box = QGroupBox("在线增强（可选 · 默认关闭）", content)
        online_form = QFormLayout(online_box)
        online_form.setSpacing(8)
        self.online_enabled_check = QCheckBox("启用在线 AI 拓展解读", online_box)
        self.online_enabled_check.setObjectName("onlineEnabledCheck")
        online_form.addRow("", self.online_enabled_check)
        self.online_endpoint_input = QLineEdit(online_box)
        self.online_endpoint_input.setObjectName("onlineEndpointInput")
        self.online_endpoint_input.setPlaceholderText("OpenAI 兼容基地址，如 https://api.example.com/v1")
        online_form.addRow("服务端点：", self.online_endpoint_input)
        self.online_model_input = QLineEdit(online_box)
        self.online_model_input.setObjectName("onlineModelInput")
        self.online_model_input.setPlaceholderText("模型名称，如 gpt-4o-mini")
        online_form.addRow("模型：", self.online_model_input)
        self.online_key_input = QLineEdit(online_box)
        self.online_key_input.setObjectName("onlineKeyInput")
        self.online_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.online_key_input.setPlaceholderText("留空表示不修改已保存密钥")
        online_form.addRow("API 密钥：", self.online_key_input)
        self.online_key_state = QLabel("", online_box)
        self.online_key_state.setObjectName("onlineKeyState")
        online_form.addRow("密钥状态：", self.online_key_state)
        online_actions = QHBoxLayout()
        self.online_save_button = QPushButton("保存在线设置", online_box)
        self.online_save_button.setObjectName("onlineSaveButton")
        self.online_save_button.clicked.connect(self._on_save_online)
        self.online_test_button = QPushButton("测试连接", online_box)
        self.online_test_button.setObjectName("onlineTestButton")
        self.online_test_button.clicked.connect(self.online_test_requested.emit)
        self.online_clear_key_button = QPushButton("清除密钥", online_box)
        self.online_clear_key_button.setObjectName("onlineClearKeyButton")
        self.online_clear_key_button.clicked.connect(self._on_clear_key)
        for button in (self.online_save_button, self.online_test_button, self.online_clear_key_button):
            online_actions.addWidget(button)
        online_actions.addStretch(1)
        online_form.addRow("", online_actions)
        self.online_status_label = QLabel("", online_box)
        self.online_status_label.setObjectName("onlineStatusLabel")
        self.online_status_label.setWordWrap(True)
        online_form.addRow("", self.online_status_label)
        privacy = QLabel(PRIVACY_NOTICE, online_box)
        privacy.setWordWrap(True)
        privacy.setObjectName("FooterDisclaimer")
        online_form.addRow("", privacy)
        layout.addWidget(online_box)

        audio_box = QGroupBox("音频与朗读（本地系统语音）", content)
        audio_form = QFormLayout(audio_box)
        audio_form.setSpacing(8)
        self.sound_enabled_check = QCheckBox("启用推演动画音效", audio_box)
        self.sound_enabled_check.setObjectName("soundEnabledCheck")
        self.sound_enabled_check.toggled.connect(self._on_audio_changed)
        audio_form.addRow("", self.sound_enabled_check)
        self.sfx_volume_slider = QSlider(Qt.Orientation.Horizontal, audio_box)
        self.sfx_volume_slider.setRange(0, 100)
        self.sfx_volume_slider.valueChanged.connect(self._on_audio_changed)
        audio_form.addRow("音效音量：", self.sfx_volume_slider)
        self.speech_rate_slider = QSlider(Qt.Orientation.Horizontal, audio_box)
        self.speech_rate_slider.setRange(60, 160)
        self.speech_rate_slider.valueChanged.connect(self._on_audio_changed)
        audio_form.addRow("朗读语速：", self.speech_rate_slider)
        self.speech_voice_combo = QComboBox(audio_box)
        self.speech_voice_combo.setObjectName("speechVoiceCombo")
        self.speech_voice_combo.currentIndexChanged.connect(self._on_audio_changed)
        audio_form.addRow("中文语音：", self.speech_voice_combo)
        self.audio_state_label = QLabel("", audio_box)
        self.audio_state_label.setObjectName("audioStateLabel")
        self.audio_state_label.setWordWrap(True)
        audio_form.addRow("状态：", self.audio_state_label)
        audio_actions = QHBoxLayout()
        self.audio_preview_button = QPushButton("试听朗读", audio_box)
        self.audio_preview_button.setObjectName("audioPreviewButton")
        self.audio_preview_button.clicked.connect(self._on_audio_preview)
        audio_actions.addWidget(self.audio_preview_button)
        audio_actions.addStretch(1)
        audio_form.addRow("", audio_actions)
        audio_note = QLabel("朗读仅在你点击「朗读解读 / 朗读本卦 / 朗读本页」时触发；使用 Windows 系统中文语音，不额外联网。", audio_box)
        audio_note.setWordWrap(True)
        audio_note.setObjectName("FooterDisclaimer")
        audio_form.addRow("", audio_note)
        layout.addWidget(audio_box)

        data_box = QGroupBox("数据管理", content)
        data_layout = QVBoxLayout(data_box)
        self.data_info = QLabel("", data_box)
        self.data_info.setWordWrap(True)
        self.data_info.setObjectName("settingsDataInfo")
        data_layout.addWidget(self.data_info)
        clear_row = QHBoxLayout()
        self.clear_history_button = QPushButton("清空全部历史", data_box)
        self.clear_history_button.setObjectName("settingsClearButton")
        self.clear_history_button.clicked.connect(self._on_clear_history)
        clear_row.addWidget(self.clear_history_button)
        clear_row.addStretch(1)
        data_layout.addLayout(clear_row)
        layout.addWidget(data_box)

        if self.learning is not None:
            learn_box = QGroupBox("学习数据", content)
            learn_layout = QVBoxLayout(learn_box)
            self.learning_info = QLabel("", learn_box)
            self.learning_info.setWordWrap(True)
            self.learning_info.setObjectName("settingsLearningInfo")
            learn_layout.addWidget(self.learning_info)
            learn_row = QHBoxLayout()
            self.clear_learning_button = QPushButton("清空学习笔记与进度", learn_box)
            self.clear_learning_button.setObjectName("settingsClearLearningButton")
            self.clear_learning_button.clicked.connect(self._on_clear_learning)
            learn_row.addWidget(self.clear_learning_button)
            learn_row.addStretch(1)
            learn_layout.addLayout(learn_row)
            layout.addWidget(learn_box)

        about = QGroupBox("关于与免责声明", content)
        about_layout = QVBoxLayout(about)
        about_layout.addWidget(QLabel(f"IChing 易学助手 v{APP_VERSION} · 内容包 v{self.app_service.content_version}", about))
        about_layout.addWidget(QLabel("经文底本：工作区《完整原文及白话解释.md》（通行本《周易》）；"
                                     "关键词与核心启示为现代通俗解读，非经文原义。", about))
        disclaimer = QLabel(DISCLAIMER_TEXT, about)
        disclaimer.setWordWrap(True)
        disclaimer.setObjectName("FooterDisclaimer")
        about_layout.addWidget(disclaimer)
        layout.addWidget(about)

        self.status_label = QLabel("", content)
        self.status_label.setObjectName("settingsStatus")
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        root.addWidget(scroll, 1)

    def refresh(self) -> None:
        self._select_by_data(self.method_combo, self.settings.default_method)
        self._select_by_data(self.rule_combo, self.settings.default_rule)
        self._select_by_data(self.category_combo, self.settings.default_category)
        self.export_dir_input.setText(self.settings.export_dir)
        self.online_enabled_check.setChecked(self.settings.online_enabled)
        self.online_endpoint_input.setText(self.settings.online_endpoint)
        self.online_model_input.setText(self.settings.online_model)
        self.online_key_input.clear()
        if self.secrets is None:
            self.online_key_state.setText("当前系统不支持安全密钥存储")
            self.online_save_button.setEnabled(False)
            self.online_test_button.setEnabled(False)
            self.online_clear_key_button.setEnabled(False)
        else:
            status = mask_secret(self.secrets.get(self.settings.online_api_key_ref))
            self.online_key_state.setText(f"Windows 凭据存储 · {status}")
        count = len(self.history.list(limit=100000))
        info = f"历史记录：{count} 条\n数据库：{self.history.db_path}"
        if self.history.corrupt_backup:
            info += f"\n检测到旧库损坏，已备份：{self.history.corrupt_backup}"
        self.data_info.setText(info)
        if self.learning is not None:
            s = self.learning.stats()
            linfo = (
                f"学习库：{self.learning.store.db_path}\n"
                f"已读 {s.read_hexagrams}/64 卦 · 书签 {s.bookmarks} · 笔记 {s.notes} · 答题 {s.total_attempts} 次"
            )
            if self.learning.store.corrupt_backup:
                linfo += f"\n旧学习库已备份：{self.learning.store.corrupt_backup}"
            self.learning_info.setText(linfo)
        self._refresh_audio()

    def _refresh_audio(self) -> None:
        self._loading_audio = True
        try:
            voices = self.audio.voice_names() if self.audio is not None else []
            self.speech_voice_combo.clear()
            self.speech_voice_combo.addItem("系统默认中文语音", "")
            for voice in voices:
                self.speech_voice_combo.addItem(voice, voice)
            saved = self.settings.speech_voice
            idx = self.speech_voice_combo.findData(saved)
            self.speech_voice_combo.setCurrentIndex(idx if idx >= 0 else 0)
            self.sound_enabled_check.setChecked(self.settings.sound_enabled)
            self.sfx_volume_slider.setValue(round(self.settings.sfx_volume * 100))
            self.speech_rate_slider.setValue(round(self.settings.speech_rate * 100))
            self.audio_state_label.setText(
                describe_audio_state(self.audio) if self.audio is not None else "音频管理器不可用，已静音"
            )
            self.audio_preview_button.setEnabled(self.audio is not None)
        finally:
            self._loading_audio = False

    def _on_audio_changed(self, *_args: object) -> None:
        if self._loading_audio:
            return
        self.settings.set_audio_config(
            sound_enabled=self.sound_enabled_check.isChecked(),
            sfx_volume=self.sfx_volume_slider.value() / 100.0,
            speech_rate=self.speech_rate_slider.value() / 100.0,
            speech_voice=str(self.speech_voice_combo.currentData() or ""),
        )
        self.audio_settings_changed.emit()

    def _on_audio_preview(self) -> None:
        if self.audio is None:
            return
        self.audio.stop_speech()
        if not self.audio.speak_script(speech_preview_script()):
            self.audio_state_label.setText(self.audio.last_error or "朗读不可用")

    @staticmethod
    def _select_by_data(combo, value: str) -> None:
        idx = combo.findData(value)
        combo.setCurrentIndex(idx if idx >= 0 else 0)

    def _on_save_defaults(self) -> None:
        self.settings.set_casting_defaults(
            self.method_combo.currentData() or "coins3",
            self.rule_combo.currentData() or "zhuxi",
            self.category_combo.currentData() or "general",
        )
        self.settings.set_export_dir(self.export_dir_input.text().strip())
        self.defaults_changed.emit()
        self.status_label.setText("默认项已保存")

    def _on_browse_export_dir(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "选择导出目录", self.export_dir_input.text())
        if directory:
            self.export_dir_input.setText(directory)
            self.settings.set_export_dir(directory)

    def _on_clear_history(self) -> None:
        answer = QMessageBox.question(self, "确认清空", "确定清空全部历史记录？此操作不可撤销。")
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.history.clear_all()
        self.defaults_changed.emit()
        self.refresh()
        self.status_label.setText("历史已清空")

    def _on_clear_learning(self) -> None:
        answer = QMessageBox.question(
            self, "确认清空", "确定清空全部书签、笔记、已读进度与答题记录？此操作不可撤销。"
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.learning.store.clear_all()
        self.defaults_changed.emit()
        self.refresh()
        self.status_label.setText("学习数据已清空")

    def _on_save_online(self) -> None:
        config = OnlineConfig(
            enabled=self.online_enabled_check.isChecked(),
            endpoint=self.online_endpoint_input.text().strip(),
            model=self.online_model_input.text().strip(),
            total_timeout=self.settings.online_total_timeout,
            api_key_ref=self.settings.online_api_key_ref,
        )
        try:
            config.validate()
        except ValueError as exc:
            self.online_status_label.setText(str(exc))
            return
        new_key = self.online_key_input.text().strip()
        try:
            if new_key and self.secrets is not None:
                self.secrets.set(new_key, config.api_key_ref)
        except (ValueError, SecretStoreError) as exc:
            self.online_status_label.setText(f"保存密钥失败：{exc}")
            return
        self.settings.set_online_config(
            enabled=config.enabled,
            endpoint=config.endpoint,
            model=config.model,
            total_timeout=config.total_timeout,
        )
        self.online_key_input.clear()
        self.refresh()
        self.online_settings_changed.emit()
        self.online_status_label.setText("在线设置已保存" + ("（密钥已加密保存）" if new_key else ""))

    def _on_clear_key(self) -> None:
        if self.secrets is None:
            return
        answer = QMessageBox.question(self, "确认清除", "确定删除已保存的 API 密钥？")
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.secrets.delete(self.settings.online_api_key_ref)
        self.online_key_input.clear()
        self.online_settings_changed.emit()
        self.refresh()
        self.online_status_label.setText("已清除 API 密钥")

    def set_online_test_status(self, text: str) -> None:
        """后台测试连接完成后由主窗口回调显示。"""
        self.online_status_label.setText(text)
