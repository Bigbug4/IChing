# -*- coding: utf-8 -*-
"""起卦页：表单输入、逐爻结果展示与错误提示。"""

from __future__ import annotations

import os
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...core.casting import DEFAULT_METHODS
from ...core.models import Hexagram, LineValue, Reading
from ...services.app_service import (
    CATEGORY_ORDER,
    MAX_QUESTION_LENGTH,
    RULE_ORDER,
    AppService,
    CastRequest,
)
from ..audio.audio_manager import AudioManager
from ..widgets.casting_animation import CastingAnimationDialog

LINE_NAMES = ("初爻", "二爻", "三爻", "四爻", "五爻", "上爻")
LINE_VALUE_NAMES = {
    LineValue.OLD_YIN: "老阴 6（动 ×）",
    LineValue.YOUNG_YANG: "少阳 7（静）",
    LineValue.YOUNG_YIN: "少阴 8（静）",
    LineValue.OLD_YANG: "老阳 9（动 ○）",
}


class CastPage(QWidget):
    """起卦表单与六爻结果；通过 signal 将 Reading 交给主窗口展示。"""

    casted = Signal(object)

    def __init__(
        self,
        service: AppService,
        parent: Optional[QWidget] = None,
        audio: Optional[AudioManager] = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.audio = audio
        self._last_reading: Optional[Reading] = None
        default_anim = os.environ.get("ICHING_DISABLE_ANIMATION", "").lower() not in ("1", "true", "yes")
        self.animation_enabled = default_anim
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 12)
        root.setSpacing(14)

        title = QLabel("卦象推演", self)
        title.setObjectName("Title")
        root.addWidget(title)
        subtitle = QLabel("静心思考关注的问题，然后生成卦象。结果仅作《易经》文化学习与自我反思参考。", self)
        subtitle.setObjectName("Subtitle")
        root.addWidget(subtitle)

        card = QFrame(self)
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 18, 20, 18)
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.question_input = QLineEdit(self)
        self.question_input.setObjectName("questionInput")
        self.question_input.setPlaceholderText("关注问题（可选，不超过 200 字）")
        self.question_input.setMaxLength(MAX_QUESTION_LENGTH)
        form.addRow("关注问题：", self.question_input)

        self.category_combo = QComboBox(self)
        self.category_combo.setObjectName("categoryCombo")
        for key, label in CATEGORY_ORDER:
            self.category_combo.addItem(label, key)
        form.addRow("关注领域：", self.category_combo)

        self.method_combo = QComboBox(self)
        self.method_combo.setObjectName("methodCombo")
        for method_id in ("coins3", "random_bits"):
            self.method_combo.addItem(DEFAULT_METHODS[method_id].display_name, method_id)
        form.addRow("推演方式：", self.method_combo)

        self.rule_combo = QComboBox(self)
        self.rule_combo.setObjectName("ruleCombo")
        for rule_id, label in RULE_ORDER:
            if rule_id in self.service.bundle.profiles:
                self.rule_combo.addItem(label, rule_id)
        form.addRow("解读规则：", self.rule_combo)

        self.seed_input = QLineEdit(self)
        self.seed_input.setObjectName("seedInput")
        self.seed_input.setPlaceholderText("留空 = 系统真随机；填非负整数可复现（仅供测试/教学）")
        form.addRow("复现 seed：", self.seed_input)

        btn_row = QHBoxLayout()
        self.animation_check = QCheckBox("推演动画", self)
        self.animation_check.setObjectName("animationToggle")
        self.animation_check.setChecked(self.animation_enabled)
        btn_row.addWidget(self.animation_check)
        btn_row.addStretch(1)
        self.cast_button = QPushButton("开始推演", self)
        self.cast_button.setObjectName("PrimaryButton")
        self.cast_button.clicked.connect(self.on_cast)
        btn_row.addWidget(self.cast_button)
        form.addRow("", btn_row)
        root.addWidget(card)

        self.error_label = QLabel("", self)
        self.error_label.setObjectName("ErrorLabel")
        self.error_label.setStyleSheet("color: #B23A2B;")
        self.error_label.setWordWrap(True)
        root.addWidget(self.error_label)

        self.lines_card = QFrame(self)
        self.lines_card.setObjectName("Card")
        lines_layout = QVBoxLayout(self.lines_card)
        lines_layout.setContentsMargins(18, 12, 18, 12)
        lines_title = QLabel("六爻结果（自上而下显示，推演自初爻而上）", self)
        lines_title.setObjectName("Subtitle")
        lines_layout.addWidget(lines_title)
        self.line_labels: list[QLabel] = []
        for _ in range(6):
            lbl = QLabel("—", self)
            lbl.setObjectName("CastLineLabel")
            lines_layout.addWidget(lbl)
            self.line_labels.append(lbl)
        root.addWidget(self.lines_card)
        root.addStretch(1)

    def on_cast(self) -> None:
        """读取表单、调用服务层起卦；失败时仅显示错误，不切换页面。"""
        self.error_label.setText("")
        request = CastRequest(
            question=self.question_input.text(),
            category=self.category_combo.currentData() or "general",
            method=self.method_combo.currentData() or "coins3",
            rule_profile_id=self.rule_combo.currentData() or "zhuxi",
            seed_text=self.seed_input.text(),
        )
        try:
            reading = self.service.cast(request)
        except ValueError as exc:
            self.error_label.setText(str(exc))
            return
        if self.animation_enabled and self.animation_check.isChecked():
            dialog = CastingAnimationDialog(reading, parent=self.window(), audio=self.audio)
            dialog.exec()
        self._last_reading = reading
        self._render_lines(reading)
        self.casted.emit(reading)

    def _render_lines(self, reading: Reading) -> None:
        for row, line_no in enumerate(range(6, 0, -1)):
            value = reading.casting.lines[line_no - 1]
            label = Hexagram.line_label(reading.primary.line_text(line_no))
            text = f"{LINE_NAMES[line_no - 1]}  {label}  {LINE_VALUE_NAMES[value]}"
            lbl = self.line_labels[row]
            lbl.setText(text)
            lbl.setStyleSheet("color: #B23A2B;" if value.is_moving else "color: #2B2823;")
