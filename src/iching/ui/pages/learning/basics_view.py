# -*- coding: utf-8 -*-
"""基础入门：阴阳、八卦、六十四卦生成与卦象关系概念。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGroupBox,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ....services.learning import BASIC_SECTIONS as SECTIONS, LEARNING_DISCLAIMER


class BasicsView(QWidget):
    """只读入门知识卡片。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        root = self._build_ui()

    def _build_ui(self) -> QVBoxLayout:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 10)
        root.setSpacing(10)
        title = QLabel("基础入门", self)
        title.setObjectName("Title")
        notice = QLabel(LEARNING_DISCLAIMER, self)
        notice.setObjectName("FooterDisclaimer")
        notice.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(notice)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(4, 2, 10, 6)
        layout.setSpacing(14)
        for heading, paragraphs in SECTIONS:
            box = QGroupBox(heading, content)
            box_layout = QVBoxLayout(box)
            box_layout.setSpacing(8)
            for text in paragraphs:
                label = QLabel("• " + text, box)
                label.setWordWrap(True)
                label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                box_layout.addWidget(label)
            layout.addWidget(box)
        layout.addStretch(1)
        scroll.setWidget(content)
        root.addWidget(scroll, 1)
        return root
