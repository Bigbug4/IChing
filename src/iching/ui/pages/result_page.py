# -*- coding: utf-8 -*-
"""结果页：卦象展示、取用依据、经文白话与定向分析。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QSizePolicy,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.models import Reading
from ...services.app_service import CATEGORY_ORDER, FOOTER_TEXT, AppService
from ...services.online import EnhanceOutcome, ONLINE_NOTICE
from ...services.speech_script import speech_script_for_reading
from ..audio.audio_manager import AudioManager
from ..widgets.hexagram_view import HexagramDiagram, HexagramGlyph


def _clear_layout(layout: QVBoxLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()


def _section_label(text: str, parent: QWidget, name: str = "") -> QLabel:
    label = QLabel(text, parent)
    if name:
        label.setObjectName(name)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


class ResultPage(QWidget):
    """只读展示解卦结果；定向分析可按分类即时切换，可嵌入历史详情复用。"""

    save_requested = Signal(object)
    favorite_requested = Signal()
    export_requested = Signal(str)
    open_in_learning = Signal(str)
    online_enhance_requested = Signal()
    online_cancel_requested = Signal()

    def __init__(
        self,
        service: AppService,
        parent: Optional[QWidget] = None,
        audio: Optional[AudioManager] = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.audio = audio
        self._reading: Optional[Reading] = None
        self._record_id: Optional[str] = None
        self._favorite = False
        self._online_available = False
        self._online_running = False
        self._speaking = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 10)
        root.setSpacing(8)

        header = QHBoxLayout()
        self.back_button = QPushButton("← 返回起卦", self)
        self.back_button.setObjectName("backButton")
        header.addWidget(self.back_button)
        self.title_label = QLabel("解卦结果", self)
        self.title_label.setObjectName("Title")
        header.addWidget(self.title_label)
        header.addStretch(1)
        self.meta_label = QLabel("", self)
        self.meta_label.setObjectName("Subtitle")
        header.addWidget(self.meta_label)
        root.addLayout(header)

        action_row = QHBoxLayout()
        self.save_button = QPushButton("保存到历史", self)
        self.save_button.setObjectName("saveButton")
        self.save_button.clicked.connect(lambda: self.save_requested.emit(self._reading))
        self.favorite_button = QPushButton("☆ 收藏", self)
        self.favorite_button.setObjectName("favoriteButton")
        self.favorite_button.clicked.connect(self.favorite_requested.emit)
        self.export_button = QPushButton("导出 ▾", self)
        self.export_button.setObjectName("exportButton")
        self.export_menu = QMenu(self.export_button)
        for fmt, label in (("md", "Markdown (.md)"), ("html", "网页 (.html)"), ("json", "结构化 (.json)")):
            self.export_menu.addAction(label, lambda f=fmt: self.export_requested.emit(f))
        self.export_button.setMenu(self.export_menu)
        self.learn_button = QPushButton("了解此卦", self)
        self.learn_button.setObjectName("learnButton")
        self.learn_button.setToolTip("跳转到易经学习模块的卦条目（不写入占卜历史）")
        self.learn_button.clicked.connect(
            lambda: self._reading and self.open_in_learning.emit(self._reading.primary.key)
        )
        self.online_button = QPushButton("在线增强", self)
        self.online_button.setObjectName("onlineEnhanceButton")
        self.online_button.setToolTip("可选：将本次取用文本发送至已配置服务做文字拓展（不影响离线解读）")
        self.online_button.clicked.connect(self.online_enhance_requested.emit)
        self.online_cancel_button = QPushButton("取消请求", self)
        self.online_cancel_button.setObjectName("onlineCancelButton")
        self.online_cancel_button.clicked.connect(self.online_cancel_requested.emit)
        self.online_cancel_button.hide()
        self.speak_button = QPushButton("朗读解读", self)
        self.speak_button.setObjectName("speakButton")
        self.speak_button.setToolTip("朗读当前分类的解读文本；再次点击或切换页面即停止")
        self.speak_button.clicked.connect(self.toggle_speech)
        self.status_label = QLabel("", self)
        self.status_label.setObjectName("StatusLabel")
        self.status_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        action_row.addWidget(self.speak_button)
        action_row.addWidget(self.save_button)
        action_row.addWidget(self.favorite_button)
        action_row.addWidget(self.export_button)
        action_row.addWidget(self.learn_button)
        action_row.addWidget(self.online_button)
        action_row.addWidget(self.online_cancel_button)
        action_row.addWidget(self.status_label, 1)
        root.addLayout(action_row)

        body = QHBoxLayout()
        body.setSpacing(14)

        # 左栏：卦象
        self.left_frame = QFrame(self)
        left = self.left_frame
        left.setObjectName("Card")
        left.setFixedWidth(240)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(14, 12, 14, 12)
        self.glyph = HexagramGlyph(parent=left)
        self.glyph.setObjectName("primaryGlyph")
        left_layout.addWidget(self.glyph, alignment=Qt.AlignmentFlag.AlignCenter)
        self.primary_name = _section_label("", left, "primaryName")
        self.primary_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.primary_name.setStyleSheet("font-size: 16px; font-weight: 700;")
        left_layout.addWidget(self.primary_name)
        self.primary_meta = _section_label("", left, "primaryMeta")
        self.primary_meta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.primary_meta.setObjectName("Subtitle")
        left_layout.addWidget(self.primary_meta)
        self.diagram = HexagramDiagram(parent=left)
        self.diagram.setObjectName("primaryDiagram")
        left_layout.addWidget(self.diagram, alignment=Qt.AlignmentFlag.AlignCenter)
        self.moving_label = _section_label("", left, "movingLabel")
        self.moving_label.setWordWrap(True)
        left_layout.addWidget(self.moving_label)
        self.relations_label = _section_label("", left, "relationsLabel")
        self.relations_label.setWordWrap(True)
        left_layout.addWidget(self.relations_label)
        left_layout.addStretch(1)
        body.addWidget(left)

        # 右栏：可滚动解读
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget(scroll)
        right = QVBoxLayout(content)
        right.setContentsMargins(6, 2, 12, 6)
        right.setSpacing(12)
        scroll.setWidget(content)

        self.focus_card = QGroupBox("取用依据与经文", content)
        self.focus_layout = QVBoxLayout(self.focus_card)
        right.addWidget(self.focus_card)

        self.text_card = QGroupBox("本卦经文与白话", content)
        self.text_layout = QVBoxLayout(self.text_card)
        right.addWidget(self.text_card)

        self.analysis_card = QGroupBox("定向分析", content)
        self.analysis_layout = QVBoxLayout(self.analysis_card)
        self.category_combo = QComboBox(content)
        self.category_combo.setObjectName("analysisCategoryCombo")
        for key, label in CATEGORY_ORDER:
            self.category_combo.addItem(label, key)
        self.category_combo.currentIndexChanged.connect(self._on_category_changed)
        self.analysis_layout.addWidget(self.category_combo)
        self.analysis_body = QVBoxLayout()
        self.analysis_layout.addLayout(self.analysis_body)
        right.addWidget(self.analysis_card)

        self.online_card = QGroupBox("AI 拓展（可选 · 非离线解读）", content)
        self.online_card.setObjectName("onlineSection")
        self.online_layout = QVBoxLayout(self.online_card)
        self.online_text_label = _section_label("", self.online_card, "onlineEnhancedText")
        self.online_layout.addWidget(self.online_text_label)
        self.online_card.hide()
        right.addWidget(self.online_card)

        self.disclaimer_label = _section_label(FOOTER_TEXT, content, "FooterDisclaimer")
        right.addWidget(self.disclaimer_label)
        right.addStretch(1)
        body.addWidget(scroll, 1)
        root.addLayout(body, 1)
        self.set_record_state(None, False)

    def set_record_state(self, record_id: Optional[str], favorite: bool = False) -> None:
        self._record_id = record_id
        self._favorite = favorite
        self.favorite_button.setText("★ 已收藏" if favorite else "☆ 收藏")
        has_reading = self._reading is not None
        self.save_button.setEnabled(has_reading and record_id is None)
        self.favorite_button.setEnabled(has_reading)
        self.export_button.setEnabled(has_reading)
        self.learn_button.setEnabled(has_reading)
        self._sync_online_button()

    def _sync_online_button(self) -> None:
        available = getattr(self, "_online_available", False)
        self.online_button.setEnabled(available and self._reading is not None and not self._online_running)

    def set_online_available(self, available: bool) -> None:
        """设置页在线配置变更后同步按钮可用性；关闭时隐藏已展示的 AI 内容。"""
        self._online_available = bool(available)
        if not available:
            self.clear_online_section()
        self._sync_online_button()

    def set_online_running(self, running: bool) -> None:
        self._online_running = bool(running)
        self.online_cancel_button.setVisible(running)
        self._sync_online_button()
        if running:
            self.set_status("正在请求在线拓展…（可取消，离线结果不受影响）")

    def clear_online_section(self) -> None:
        self.online_text_label.setText("")
        self.online_card.hide()

    def set_online_outcome(self, outcome: EnhanceOutcome) -> None:
        """成功时追加显著标注的 AI 拓展块；失败仅非阻塞提示，绝不改动离线解读。"""
        self.set_online_running(False)
        if outcome.ok and outcome.text:
            self.online_text_label.setText(outcome.render_block())
            self.online_card.setTitle(f"AI 拓展 · {ONLINE_NOTICE}")
            self.online_card.show()
            self.set_status("已追加 AI 拓展（仅供拓展思路）")
        else:
            self.clear_online_section()
            self.set_status(outcome.error_message or "在线增强不可用，已保留离线解读")

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def stop_speech(self) -> None:
        """停止朗读并恢复按钮文案。"""
        if self.audio is not None:
            self.audio.stop_speech()
        self._speaking = False
        self.speak_button.setText("朗读解读")

    def toggle_speech(self) -> None:
        if self._speaking:
            self.stop_speech()
            return
        if self._reading is None or self.audio is None:
            return
        category = self.category_combo.currentData() or "general"
        reading = self.service.with_category(self._reading, str(category))
        script = speech_script_for_reading(reading)
        if not self.audio.speak_script(script):
            self.set_status(self.audio.last_error or "当前系统不支持朗读")
            self.stop_speech()
            return
        self._speaking = True
        self.speak_button.setText("停止朗读")
        self.set_status("正在朗读解读（可随时点击停止）")

    def clear(self) -> None:
        """清空展示区（历史列表无选中项时调用）。"""
        self.stop_speech()
        self._reading = None
        self.set_record_state(None, False)
        self.clear_online_section()
        self.meta_label.setText("")
        self.glyph.set_hexagram(None)
        self.primary_name.setText("")
        self.primary_meta.setText("")
        self.diagram.set_data(None)
        self.moving_label.setText("")
        self.relations_label.setText("")
        for layout in (self.focus_layout, self.text_layout, self.analysis_body):
            _clear_layout(layout)

    def set_action_visible(self, visible: bool) -> None:
        self.title_label.setVisible(visible)
        for widget in (self.back_button, self.speak_button, self.save_button, self.favorite_button,
                       self.export_button, self.learn_button, self.online_button,
                       self.online_cancel_button, self.status_label):
            widget.setVisible(visible)
        if not visible:
            self.online_card.hide()

    def set_compact(self, compact: bool) -> None:
        """历史详情内嵌时压缩左栏，留出更多解读宽度。"""
        self.left_frame.setFixedWidth(195 if compact else 240)

    def set_reading(self, reading: Reading, record_id: Optional[str] = None, favorite: bool = False) -> None:
        self.stop_speech()
        self._reading = reading
        self.set_record_state(record_id, favorite)
        self.clear_online_section()
        self.status_label.setText("")
        casting = reading.casting
        seed_note = f" · seed={casting.seed}（可复现模式）" if casting.seed is not None else ""
        self.meta_label.setText(
            f"{casting.created_at} · {casting.method}{seed_note} · "
            f"规则 v{reading.rule_profile_version} · 内容 v{reading.content_version}"
        )
        self.glyph.set_hexagram(reading.primary)
        self.primary_name.setText(f"第{reading.primary.number}卦  {reading.primary.name}")
        self.primary_meta.setText(
            f"{reading.primary.key} · {reading.primary.upper}上{reading.primary.lower}下"
        )
        self.diagram.set_data(reading.primary, casting.moving_positions)
        moving = casting.moving_positions
        self.moving_label.setText(
            "动爻：" + "、".join(str(p) for p in moving) if moving else "动爻：无（静卦）"
        )
        changed = reading.changed
        self.relations_label.setText(
            f"之卦：{changed.name if changed else '无'}\n"
            f"错卦：{reading.transforms['cuo'].name}\n"
            f"综卦：{reading.transforms['zong'].name}\n"
            f"互卦：{reading.transforms['hu'].name}"
        )
        self._render_focus(reading)
        self._render_text(reading)
        # 同步分类下拉框，再渲染定向分析
        category = casting.category if casting.category in dict(CATEGORY_ORDER) else "general"
        idx = self.category_combo.findData(category)
        self.category_combo.blockSignals(True)
        self.category_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.category_combo.blockSignals(False)
        self._render_analysis(reading.analysis)

    def _render_focus(self, reading: Reading) -> None:
        _clear_layout(self.focus_layout)
        step = reading.trace[0]
        self.focus_layout.addWidget(
            _section_label(f"{step.moving_count} 爻动 → {step.rule_text}", self.focus_card, "ruleText")
        )
        self.focus_layout.addWidget(
            _section_label(f"出处：{step.citation}", self.focus_card, "ruleCitation")
        )
        trace_box = QGroupBox("取用追溯", self.focus_card)
        trace_box.setCheckable(True)
        trace_box.setChecked(False)
        trace_layout = QVBoxLayout(trace_box)
        trace_layout.addWidget(_section_label("选中文本：" + " / ".join(step.selections), trace_box))
        self.focus_layout.addWidget(trace_box)
        for item in reading.focus_texts:
            prefix = "【主】" if item.primary else "【辅】"
            label = _section_label(
                f"{prefix}{item.label}：{item.text}", self.focus_card, "focusText"
            )
            if item.primary:
                label.setStyleSheet("color: #B23A2B; font-weight: 600;")
            self.focus_layout.addWidget(label)

    def _render_text(self, reading: Reading) -> None:
        _clear_layout(self.text_layout)
        h = reading.primary
        self.text_layout.addWidget(_section_label(f"卦辞：{h.judgment}", self.text_card, "judgmentText"))
        self.text_layout.addWidget(_section_label(f"白话：{h.translation}", self.text_card, "translationText"))
        self.text_layout.addWidget(
            _section_label("关键词：" + "、".join(h.keywords), self.text_card, "keywordsText")
        )
        self.text_layout.addWidget(_section_label(f"核心启示：{h.insight}", self.text_card, "insightText"))
        if h.use:
            self.text_layout.addWidget(_section_label(h.use, self.text_card, "useText"))
        for idx, line_text in enumerate(h.lines, start=1):
            mark = "  ← 动" if idx in reading.casting.moving_positions else ""
            self.text_layout.addWidget(_section_label(line_text + mark, self.text_card, "lineText"))

    def _on_category_changed(self) -> None:
        self.stop_speech()
        if self._reading is None:
            return
        category = self.category_combo.currentData() or "general"
        self._render_analysis(self.service.with_category(self._reading, category).analysis)

    def _render_analysis(self, analysis: Optional[dict[str, object]]) -> None:
        _clear_layout(self.analysis_body)
        if not analysis:
            return
        self.analysis_body.addWidget(
            _section_label(str(analysis.get("title", "")), self.analysis_card, "analysisTitle")
        )
        self.analysis_body.addWidget(_section_label(str(analysis.get("intro", "")), self.analysis_card))
        self.analysis_body.addWidget(
            _section_label("观察视角：" + str(analysis.get("perspective", "")), self.analysis_card)
        )
        questions = analysis.get("reflection_questions") or []
        if questions:
            self.analysis_body.addWidget(_section_label("反思问题：", self.analysis_card))
            for q in questions:  # type: ignore[union-attr]
                self.analysis_body.addWidget(_section_label("· " + str(q), self.analysis_card))
        tips = analysis.get("action_tips") or []
        if tips:
            self.analysis_body.addWidget(_section_label("行动提示：", self.analysis_card))
            for tip in tips:  # type: ignore[union-attr]
                self.analysis_body.addWidget(_section_label("· " + str(tip), self.analysis_card))
        disclaimers = analysis.get("disclaimers") or []
        for text in disclaimers:  # type: ignore[union-attr]
            self.analysis_body.addWidget(_section_label(str(text), self.analysis_card, "FooterDisclaimer"))
