# -*- coding: utf-8 -*-
"""易经学习主页面：四个子视图的组合与导航。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ....services.learning import LearningService
from ...audio.audio_manager import AudioManager
from .basics_view import BasicsView
from .quiz_view import QuizView
from .reader_view import ReaderView
from .relations_view import RelationsView

SUB_PAGES = ("基础入门", "六十四卦阅读器", "卦象关系图谱", "练习与进度")


class LearningPage(QWidget):
    """正交学习入口：只读内容包与学习库，不调用起卦/规则/解读。"""

    def __init__(
        self,
        service: LearningService,
        parent: Optional[QWidget] = None,
        audio: Optional[AudioManager] = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self._build_ui(audio)
        self.switch_sub_page(0)

    def _build_ui(self, audio: Optional[AudioManager]) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        nav = QFrame(self)
        nav.setObjectName("NavBar")
        nav_layout = QHBoxLayout(nav)
        nav.setMinimumHeight(40)
        nav_layout.setContentsMargins(16, 2, 16, 2)
        nav_layout.setSpacing(4)
        self.sub_buttons: list[QPushButton] = []
        for idx, label in enumerate(SUB_PAGES):
            btn = QPushButton(label, nav)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _checked=False, i=idx: self.switch_sub_page(i))
            nav_layout.addWidget(btn)
            self.sub_buttons.append(btn)
        nav_layout.addStretch(1)
        root.addWidget(nav)

        self.stack = QStackedWidget(self)
        self.basics_view = BasicsView(self.stack, audio=audio)
        self.reader_view = ReaderView(self.service, self.stack, audio=audio)
        self.relations_view = RelationsView(self.service, self.stack)
        self.quiz_view = QuizView(self.service, self.stack)
        for view in (self.basics_view, self.reader_view, self.relations_view, self.quiz_view):
            self.stack.addWidget(view)
        root.addWidget(self.stack, 1)

        self.reader_view.open_hexagram.connect(self.open_hexagram)
        self.relations_view.open_hexagram.connect(self.open_hexagram)

    def switch_sub_page(self, index: int) -> None:
        if not 0 <= index < self.stack.count():
            return
        self.basics_view.stop_speech()
        self.reader_view.stop_speech()
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.sub_buttons):
            btn.setChecked(i == index)
        if index == 3:
            self.quiz_view.refresh_stats()
        if index == 1:
            self.reader_view.refresh()

    def open_hexagram(self, key: str) -> None:
        """从关系图谱或占卜结果页跳转到指定卦的阅读视图（单向，不写占卜历史）。"""
        self.reader_view.select_hexagram(key)
        self.switch_sub_page(1)

    def refresh(self) -> None:
        self.reader_view.refresh()
        self.quiz_view.refresh_stats()
