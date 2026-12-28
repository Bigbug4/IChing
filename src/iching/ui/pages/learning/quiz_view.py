# -*- coding: utf-8 -*-
"""练习与进度：题库确定性派生、客观答题、错题回顾与学习统计。"""

from __future__ import annotations

from collections import defaultdict
from typing import Optional

from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ....services.learning import LearningService, LEARNING_DISCLAIMER
from ....services.quiz_generator import QUESTION_KINDS, Question


class QuizView(QWidget):
    """只调用 LearningService 的题目与答题记录，不涉及占卜结论。"""

    def __init__(self, service: LearningService, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.service = service
        self._questions: tuple[Question, ...] = ()
        self._index = 0
        self._selected: Optional[str] = None
        self._build_ui()
        self.refresh_stats()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 10)
        root.setSpacing(10)
        title = QLabel("练习与进度", self)
        title.setObjectName("Title")
        notice = QLabel(LEARNING_DISCLAIMER, self)
        notice.setObjectName("FooterDisclaimer")
        notice.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(notice)

        self.stats_label = QLabel("", self)
        self.stats_label.setObjectName("learningStats")
        self.stats_label.setWordWrap(True)
        root.addWidget(self.stats_label)

        setup = QGroupBox("选择题型与题量", self)
        setup_layout = QVBoxLayout(setup)
        self.all_kinds_check = QCheckBox("全部题型", setup)
        self.all_kinds_check.setChecked(True)
        self.all_kinds_check.stateChanged.connect(self._on_all_kinds_changed)
        setup_layout.addWidget(self.all_kinds_check)
        kind_row = QHBoxLayout()
        self.kind_checks: dict[str, QCheckBox] = {}
        for kind, label in QUESTION_KINDS:
            chk = QCheckBox(label, setup)
            chk.setChecked(True)
            chk.stateChanged.connect(self._on_kind_changed)
            self.kind_checks[kind] = chk
            kind_row.addWidget(chk)
        setup_layout.addLayout(kind_row)
        ctrl_row = QHBoxLayout()
        ctrl_row.addWidget(QLabel("题量：", setup))
        self.limit_spin = QSpinBox(setup)
        self.limit_spin.setRange(1, 100)
        self.limit_spin.setValue(10)
        self.start_button = QPushButton("开始练习", setup)
        self.start_button.setObjectName("learningStartQuizButton")
        self.start_button.clicked.connect(self.start_quiz)
        self.wrong_button = QPushButton("错题回顾", setup)
        self.wrong_button.clicked.connect(self.review_wrong)
        ctrl_row.addWidget(self.limit_spin)
        ctrl_row.addWidget(self.start_button)
        ctrl_row.addWidget(self.wrong_button)
        ctrl_row.addStretch(1)
        setup_layout.addLayout(ctrl_row)
        root.addWidget(setup)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget(scroll)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(4, 2, 10, 6)
        layout.setSpacing(12)
        scroll.setWidget(host)

        self.quiz_card = QFrame(host)
        self.quiz_card.setObjectName("Card")
        quiz_layout = QVBoxLayout(self.quiz_card)
        self.progress_label = QLabel("尚未开始练习，点击上方「开始练习」或「错题回顾」。", self.quiz_card)
        self.progress_label.setObjectName("Subtitle")
        quiz_layout.addWidget(self.progress_label)
        self.prompt_label = QLabel("", self.quiz_card)
        self.prompt_label.setObjectName("Title")
        self.prompt_label.setWordWrap(True)
        quiz_layout.addWidget(self.prompt_label)
        self.radio_group: list[QRadioButton] = []
        self.options_layout = QVBoxLayout()
        quiz_layout.addLayout(self.options_layout)
        action_row = QHBoxLayout()
        self.submit_button = QPushButton("提交答案", self.quiz_card)
        self.submit_button.setObjectName("learningSubmitButton")
        self.submit_button.setEnabled(False)
        self.submit_button.clicked.connect(self.submit_answer)
        self.next_button = QPushButton("下一题", self.quiz_card)
        self.next_button.setEnabled(False)
        self.next_button.clicked.connect(self.next_question)
        action_row.addWidget(self.submit_button)
        action_row.addWidget(self.next_button)
        action_row.addStretch(1)
        quiz_layout.addLayout(action_row)
        self.feedback_label = QLabel("", self.quiz_card)
        self.feedback_label.setWordWrap(True)
        quiz_layout.addWidget(self.feedback_label)
        layout.addWidget(self.quiz_card)
        layout.addStretch(1)
        root.addWidget(scroll, 1)

    def refresh_stats(self) -> None:
        s = self.service.stats()
        rate = f"{s.correct_attempts / s.total_attempts:.0%}" if s.total_attempts else "—"
        self.stats_label.setText(
            f"已读 {s.read_hexagrams}/64 卦 · 书签 {s.bookmarks} · 笔记 {s.notes} · "
            f"累计答题 {s.total_attempts} 次（正确率 {rate}）· 错题 {len(s.wrong_question_ids)} 道"
        )

    def _selected_kinds(self) -> list[str]:
        return [k for k, chk in self.kind_checks.items() if chk.isChecked()]

    def _on_all_kinds_changed(self, state: int) -> None:
        for chk in self.kind_checks.values():
            chk.blockSignals(True)
            chk.setChecked(state != 0)
            chk.blockSignals(False)

    def _on_kind_changed(self) -> None:
        selected = self._selected_kinds()
        self.all_kinds_check.blockSignals(True)
        self.all_kinds_check.setChecked(len(selected) == len(self.kind_checks))
        self.all_kinds_check.blockSignals(False)

    @staticmethod
    def _sample(pool: tuple[Question, ...], limit: int) -> tuple[Question, ...]:
        by_kind: dict[str, list[Question]] = defaultdict(list)
        for q in pool:
            by_kind[q.kind].append(q)
        order = [k for k, _ in QUESTION_KINDS if by_kind.get(k)]
        out: list[Question] = []
        while len(out) < limit and order:
            for kind in list(order):
                if not by_kind[kind]:
                    order.remove(kind)
                    continue
                out.append(by_kind[kind].pop(0))
                if len(out) >= limit:
                    break
        return tuple(out)

    def start_quiz(self) -> None:
        kinds = self._selected_kinds()
        if not kinds:
            self.progress_label.setText("请至少选择一种题型。")
            return
        pool = self.service.questions(kinds)
        self._questions = self._sample(pool, self.limit_spin.value())
        self._index = 0
        self._show_current()

    def review_wrong(self) -> None:
        self._questions = self.service.wrong_questions()
        self._index = 0
        if not self._questions:
            self.progress_label.setText("暂无错题，先完成一组练习吧。")
            self.prompt_label.clear()
            self._clear_radios()
            self.feedback_label.clear()
            self.submit_button.setEnabled(False)
            self.next_button.setEnabled(False)
            return
        self._show_current()

    def _clear_radios(self) -> None:
        while self.options_layout.count():
            item = self.options_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self.radio_group.clear()

    def _show_current(self) -> None:
        self._clear_radios()
        self._selected = None
        self.feedback_label.clear()
        self.submit_button.setEnabled(False)
        self.next_button.setEnabled(False)
        if not self._questions:
            self.progress_label.setText("暂无题目。")
            return
        if self._index >= len(self._questions):
            self.progress_label.setText(f"本组练习完成，共 {len(self._questions)} 题。")
            self.prompt_label.clear()
            self.refresh_stats()
            return
        q = self._questions[self._index]
        self.progress_label.setText(
            f"第 {self._index + 1} / {len(self._questions)} 题 · {q.kind_label} · 题号 {q.id}"
        )
        self.prompt_label.setText(q.prompt)
        for idx, option in enumerate(q.options):
            radio = QRadioButton(option, self.quiz_card)
            radio.setObjectName("learningOption")
            radio.toggled.connect(lambda checked, value=option: self._on_option(checked, value))
            self.options_layout.addWidget(radio)
            self.radio_group.append(radio)
            if idx == 0:
                radio.setAutoExclusive(True)

    def _on_option(self, checked: bool, value: str) -> None:
        if checked:
            self._selected = value
            self.submit_button.setEnabled(True)

    def submit_answer(self) -> None:
        if self._selected is None or self._index >= len(self._questions):
            return
        q = self._questions[self._index]
        result = self.service.submit_answer(q, self._selected)
        prefix = "✓ 正确" if result.correct else "✗ 不正确"
        self.feedback_label.setObjectName("PrimaryBadge" if not result.correct else "")
        self.feedback_label.setText(
            f"{prefix}。正确答案：{result.answer}\n解析：{result.explanation}"
        )
        for radio in self.radio_group:
            radio.setEnabled(False)
        self.submit_button.setEnabled(False)
        self.next_button.setEnabled(True)
        self.refresh_stats()

    def next_question(self) -> None:
        self._index += 1
        self._show_current()
