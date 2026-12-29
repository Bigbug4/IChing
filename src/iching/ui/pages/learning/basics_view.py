# -*- coding: utf-8 -*-
"""基础入门：阴阳、八卦、六十四卦生成与卦象关系概念。"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ....services.learning import BASIC_SECTIONS as SECTIONS, LEARNING_DISCLAIMER
from ....services.speech_script import speech_script_for_basics
from ...audio.audio_manager import AudioManager


class BasicsView(QWidget):
    """只读入门知识卡片。"""

    def __init__(self, parent: QWidget | None = None, audio: AudioManager | None = None) -> None:
        super().__init__(parent)
        self.audio = audio
        self._speaking = False
        root = self._build_ui()

    def stop_speech(self) -> None:
        if self.audio is not None:
            self.audio.stop_speech()
        self._speaking = False
        self.speak_button.setText("朗读本页")

    def toggle_speech(self) -> None:
        if self._speaking:
            self.stop_speech()
            return
        if self.audio is None:
            return
        if not self.audio.speak_script(speech_script_for_basics()):
            self.stop_speech()
            return
        self._speaking = True
        self.speak_button.setText("停止朗读")

    def _build_ui(self) -> QVBoxLayout:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 10)
        root.setSpacing(10)
        header = QHBoxLayout()
        title = QLabel("基础入门", self)
        title.setObjectName("Title")
        header.addWidget(title)
        header.addStretch(1)
        self.speak_button = QPushButton("朗读本页", self)
        self.speak_button.setObjectName("basicsSpeakButton")
        self.speak_button.setEnabled(self.audio is not None)
        self.speak_button.clicked.connect(self.toggle_speech)
        header.addWidget(self.speak_button)
        root.addLayout(header)
        notice = QLabel(LEARNING_DISCLAIMER, self)
        notice.setObjectName("FooterDisclaimer")
        notice.setWordWrap(True)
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
