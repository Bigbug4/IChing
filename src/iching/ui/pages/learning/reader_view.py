# -*- coding: utf-8 -*-
"""六十四卦阅读器：检索、经文/白话/通俗解读分栏、书签与笔记。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ....core.models import Hexagram
from ....services.learning import HexagramDetail, LearningService, LEARNING_DISCLAIMER
from ....services.speech_script import speech_script_for_learning_detail
from ...audio.audio_manager import AudioManager
from ...widgets.hexagram_view import HexagramGlyph

FIELDS = (("all", "全部"), ("name", "卦名"), ("number", "卦序"),
          ("key", "二进制"), ("trigram", "上下卦"), ("keyword", "关键词"))
RELATION_LABELS = (("cuo", "错卦"), ("zong", "综卦"), ("hu", "互卦"))


def _label(text: str, parent: QWidget, object_name: str = "") -> QLabel:
    lbl = QLabel(text, parent)
    if object_name:
        lbl.setObjectName(object_name)
    lbl.setWordWrap(True)
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lbl


class ReaderView(QWidget):
    """经文与解读分栏展示，只读内容包 + 学习库，不产生占卜结论。"""

    open_hexagram = Signal(str)

    def __init__(
        self,
        service: LearningService,
        parent: Optional[QWidget] = None,
        audio: Optional[AudioManager] = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.audio = audio
        self._current_key: Optional[str] = None
        self._current_detail: Optional[HexagramDetail] = None
        self._speaking = False
        self.detail_host: Optional[QWidget] = None
        self._build_ui()
        self.refresh()
        if self.list_widget.count():
            self.list_widget.setCurrentRow(0)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 8)
        root.setSpacing(8)
        notice = QLabel(LEARNING_DISCLAIMER, self)
        notice.setObjectName("FooterDisclaimer")
        notice.setWordWrap(True)
        root.addWidget(notice)

        toolbar = QHBoxLayout()
        self.speak_button = QPushButton("朗读本卦", self)
        self.speak_button.setObjectName("learningSpeakButton")
        self.speak_button.setEnabled(False)
        self.speak_button.clicked.connect(self.toggle_speech)
        toolbar.addWidget(self.speak_button)
        toolbar.addStretch(1)
        root.addLayout(toolbar)

        body = QHBoxLayout()
        body.setSpacing(12)

        left = QFrame(self)
        left.setObjectName("Card")
        left.setFixedWidth(290)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(10, 10, 10, 10)
        left_layout.setSpacing(8)
        search_row = QHBoxLayout()
        self.search_input = QLineEdit(left)
        self.search_input.setObjectName("learningSearch")
        self.search_input.setPlaceholderText("搜索卦名 / 卦序 / key / 关键词")
        self.search_input.textChanged.connect(self.refresh)
        self.field_combo = QComboBox(left)
        for value, text in FIELDS:
            self.field_combo.addItem(text, value)
        self.field_combo.currentIndexChanged.connect(self.refresh)
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.field_combo)
        left_layout.addLayout(search_row)
        self.list_widget = QListWidget(left)
        self.list_widget.setObjectName("learningList")
        self.list_widget.currentItemChanged.connect(self._on_selection_changed)
        left_layout.addWidget(self.list_widget, 1)
        self.count_label = QLabel("", left)
        self.count_label.setObjectName("Subtitle")
        left_layout.addWidget(self.count_label)
        body.addWidget(left)

        self.detail_scroll = QScrollArea(self)
        self.detail_scroll.setWidgetResizable(True)
        self.detail_scroll.setFrameShape(QFrame.Shape.NoFrame)
        body.addWidget(self.detail_scroll, 1)
        root.addLayout(body, 1)

    def refresh(self) -> None:
        field = self.field_combo.currentData() or "all"
        items = self.service.search(self.search_input.text(), field)
        read_keys = set(self.service.store.read_keys())
        bookmarked = set(self.service.store.bookmarked_keys())
        current = self._current_key
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for h in items:
            marks = ("★" if h.key in bookmarked else "") + ("·已读" if h.key in read_keys else "")
            text = f"第{h.number:02d}卦  {h.name}  {h.key}" + (f"  {marks}" if marks else "")
            self.list_widget.addItem(text)
            self.list_widget.item(self.list_widget.count() - 1).setData(Qt.ItemDataRole.UserRole, h.key)
        self.count_label.setText(f"共 {len(items)} / 64 卦")
        row = next((i for i, h in enumerate(items) if h.key == current), 0)
        if items:
            self.list_widget.setCurrentRow(row)
        self.list_widget.blockSignals(False)
        if items:
            self._load_detail(items[row].key, mark_read=items[row].key != current)
        else:
            self._clear_detail()

    def select_hexagram(self, key: str) -> None:
        """供外部（关系图谱、占卜结果页）跳转到指定卦。"""
        self.service.catalog.by_key(key)
        self.search_input.blockSignals(True)
        self.field_combo.blockSignals(True)
        self.search_input.clear()
        self.field_combo.setCurrentIndex(0)
        self.field_combo.blockSignals(False)
        self.search_input.blockSignals(False)
        self._current_key = key
        self.refresh()
        self._load_detail(key, mark_read=True)

    def _on_selection_changed(self, current, previous) -> None:  # noqa: ANN001
        del previous
        if current is None:
            return
        key = current.data(Qt.ItemDataRole.UserRole)
        if key and key != self._current_key:
            self._load_detail(key, mark_read=True)

    def stop_speech(self) -> None:
        if self.audio is not None:
            self.audio.stop_speech()
        self._speaking = False
        self.speak_button.setText("朗读本卦")

    def toggle_speech(self) -> None:
        if self._speaking:
            self.stop_speech()
            return
        if self._current_detail is None or self.audio is None:
            return
        script = speech_script_for_learning_detail(self._current_detail)
        if not self.audio.speak_script(script):
            self.stop_speech()
            return
        self._speaking = True
        self.speak_button.setText("停止朗读")

    def _clear_detail(self) -> None:
        self.stop_speech()
        self._current_detail = None
        self.speak_button.setEnabled(False)
        self.detail_host = None
        self.detail_scroll.setWidget(None)

    def _load_detail(self, key: str, mark_read: bool = False) -> None:
        self.stop_speech()
        self._current_key = key
        detail = self.service.detail(key, mark_read=mark_read)
        self._render_detail(detail)
        self.detail_scroll.verticalScrollBar().setValue(0)

    def _render_detail(self, detail: HexagramDetail) -> None:
        """每次构造全新内容面板：交给 QScrollArea 后旧面板由 Qt 释放，避免布局状态残留。"""
        self._current_detail = detail
        self.speak_button.setEnabled(self.audio is not None)
        h = detail.hexagram
        host = QWidget(self.detail_scroll)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(4, 2, 12, 6)
        layout.setSpacing(12)

        header = QHBoxLayout()
        glyph = HexagramGlyph(h, host)
        header.addWidget(glyph)
        info = QVBoxLayout()
        title = QLabel(f"第{h.number}卦  {h.name}", host)
        title.setObjectName("Title")
        info.addWidget(title)
        info.addWidget(_label(
            f"二进制 key：{h.key}（上爻→初爻） · {h.upper}上{h.lower}下 · "
            f"已读 {detail.read_count} 次" + (" · ★ 已加书签" if detail.bookmarked else ""),
            host, "Subtitle",
        ))
        actions = QHBoxLayout()
        self.bookmark_button = QPushButton("★ 取消书签" if detail.bookmarked else "☆ 加书签", host)
        self.bookmark_button.setObjectName("learningBookmarkButton")
        self.bookmark_button.clicked.connect(self._on_toggle_bookmark)
        actions.addWidget(self.bookmark_button)
        self.export_button = QPushButton("导出学习笔记 ▾", host)
        menu = QMenu(self.export_button)
        menu.addAction("Markdown", lambda: self._on_export_notes("md"))
        menu.addAction("HTML", lambda: self._on_export_notes("html"))
        self.export_button.setMenu(menu)
        actions.addWidget(self.export_button)
        actions.addStretch(1)
        info.addLayout(actions)
        header.addLayout(info, 1)
        layout.addLayout(header)

        rel_box = QGroupBox("卦象关系（引擎实时计算 · 点击跳转）", host)
        rel_row = QHBoxLayout(rel_box)
        for role, label in RELATION_LABELS:
            target = detail.transforms[role]
            btn = QPushButton(f"{label}：{target.name}（{target.key}）", rel_box)
            btn.setObjectName("learningRelationButton")
            btn.clicked.connect(lambda _checked=False, k=target.key: self.open_hexagram.emit(k))
            rel_row.addWidget(btn)
        layout.addWidget(rel_box)

        jing = QGroupBox("经文（通行本《周易》）", host)
        jing_layout = QVBoxLayout(jing)
        jing_layout.addWidget(_label("卦辞：" + h.judgment, jing))
        for line_text in h.lines:
            jing_layout.addWidget(_label(line_text, jing))
        if h.use:
            jing_layout.addWidget(_label(h.use, jing, "PrimaryBadge"))
        layout.addWidget(jing)

        vernacular = QGroupBox("白话与象传（现代通俗解读，非经文原义）", host)
        vern_layout = QVBoxLayout(vernacular)
        vern_layout.addWidget(_label(h.translation, vernacular))
        if h.xiang:
            vern_layout.addWidget(_label("象：" + h.xiang, vernacular))
        layout.addWidget(vernacular)

        summary = QGroupBox("关键词与核心启示（源自《六十四卦.md》，非经文原义）", host)
        sum_layout = QVBoxLayout(summary)
        sum_layout.addWidget(_label("关键词：" + " / ".join(h.keywords), summary))
        sum_layout.addWidget(_label(h.insight, summary))
        layout.addWidget(summary)

        notes = QGroupBox("我的笔记（仅保存在本机学习库）", host)
        notes_layout = QVBoxLayout(notes)
        self.note_input = QPlainTextEdit(notes)
        self.note_input.setObjectName("learningNoteInput")
        self.note_input.setPlaceholderText("写下你的阅读心得（不超过 2000 字）")
        self.note_input.setFixedHeight(76)
        note_actions = QHBoxLayout()
        self.save_note_button = QPushButton("保存笔记", notes)
        self.save_note_button.setObjectName("learningSaveNoteButton")
        self.save_note_button.clicked.connect(self._on_save_note)
        self.note_status = QLabel("", notes)
        self.note_status.setObjectName("Subtitle")
        note_actions.addWidget(self.save_note_button)
        note_actions.addWidget(self.note_status)
        note_actions.addStretch(1)
        notes_layout.addWidget(self.note_input)
        notes_layout.addLayout(note_actions)
        for note in detail.notes:
            row = QHBoxLayout()
            row.addWidget(_label(f"• {note.text}（{note.updated_at[:16]}）", notes), 1)
            del_btn = QPushButton("删除", notes)
            del_btn.clicked.connect(lambda _checked=False, nid=note.id: self._on_delete_note(nid))
            row.addWidget(del_btn)
            notes_layout.addLayout(row)
        if not detail.notes:
            notes_layout.addWidget(_label("（暂无笔记）", notes, "Subtitle"))
        layout.addWidget(notes)

        layout.addWidget(_label(
            f"来源：{h.source.get('jing', '')}；{h.source.get('keywords_insight', '')}；"
            f"交叉校验：{h.source.get('crosscheck', '')}",
            host, "Subtitle",
        ))
        layout.addStretch(1)

        self.detail_host = host
        self.detail_scroll.setWidget(host)

    def _on_toggle_bookmark(self) -> None:
        if self._current_key:
            self.service.toggle_bookmark(self._current_key)
            self._load_detail(self._current_key)
            self.refresh()

    def _on_save_note(self) -> None:
        if not self._current_key:
            return
        try:
            self.service.add_note(self._current_key, self.note_input.toPlainText())
        except Exception as exc:  # noqa: BLE001 - 用户可见提示
            self.note_status.setText(str(exc))
            return
        self._load_detail(self._current_key)
        self.refresh()
        self.note_status.setText("笔记已保存")

    def _on_delete_note(self, note_id: int) -> None:
        self.service.delete_note(note_id)
        if self._current_key:
            self._load_detail(self._current_key)
            self.refresh()
            self.note_status.setText("笔记已删除")

    def _on_export_notes(self, fmt: str) -> None:
        try:
            path = self.service.export_notes(fmt)
            self.note_status.setText(f"已导出：{path}")
        except OSError as exc:
            self.note_status.setText(str(exc))
