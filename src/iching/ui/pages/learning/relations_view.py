# -*- coding: utf-8 -*-
"""卦象关系图谱：错/综/互卦实时计算与性质统计。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ....core.models import Hexagram
from ....services.learning import LearningService, LEARNING_DISCLAIMER
from ...widgets.hexagram_view import HexagramGlyph

RELATIONS = (("cuo", "错卦（旁通）", "六爻阴阳全部反转"),
             ("zong", "综卦（覆卦）", "整卦上下颠倒"),
             ("hu", "互卦", "二三四爻为下互、三四五爻为上互"))


class RelationsView(QWidget):
    """只依赖 core 卦象变换与内容包，不调用起卦或解卦规则。"""

    open_hexagram = Signal(str)

    def __init__(self, service: LearningService, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.service = service
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 10)
        root.setSpacing(10)
        title = QLabel("卦象关系图谱", self)
        title.setObjectName("Title")
        notice = QLabel(LEARNING_DISCLAIMER, self)
        notice.setObjectName("FooterDisclaimer")
        notice.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(notice)

        pick = QHBoxLayout()
        pick.addWidget(QLabel("本卦：", self))
        self.combo = QComboBox(self)
        self.combo.setObjectName("learningRelationCombo")
        for h in self.service.catalog.all:
            self.combo.addItem(f"第{h.number:02d}卦  {h.name}（{h.key}）", h.key)
        self.combo.currentIndexChanged.connect(self.refresh)
        pick.addWidget(self.combo, 1)
        root.addLayout(pick)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget(scroll)
        layout = QVBoxLayout(host)
        layout.setContentsMargins(4, 2, 10, 6)
        layout.setSpacing(14)
        scroll.setWidget(host)

        self.cards_layout = QHBoxLayout()
        self.cards: dict[str, tuple[HexagramGlyph, QLabel, QLabel]] = {}
        for role, heading, desc in RELATIONS:
            box = QGroupBox(heading, host)
            col = QVBoxLayout(box)
            glyph = HexagramGlyph(None, box)
            name_lbl = QLabel("", box)
            name_lbl.setObjectName("PrimaryBadge")
            key_lbl = QLabel("", box)
            key_lbl.setObjectName("Subtitle")
            col.addWidget(glyph, alignment=Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(name_lbl, alignment=Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(key_lbl, alignment=Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(QLabel(desc, box))
            btn = QPushButton("在阅读器中查看", box)
            btn.clicked.connect(lambda _checked=False, r=role: self._open_relation(r))
            col.addWidget(btn)
            self.cards[role] = (glyph, name_lbl, key_lbl)
            self.cards_layout.addWidget(box)
        layout.addLayout(self.cards_layout)

        stats = self.service.relation_stats()
        stat_box = QGroupBox("六十四卦关系性质（由引擎计算）", host)
        stat_layout = QVBoxLayout(stat_box)
        info = QLabel(
            f"总计 {stats.total} 卦：错卦 {stats.cuo_pairs} 对；"
            f"综卦 {stats.zong_pairs} 组（其中 8 个自综卦 + 28 对互综）；"
            f"互卦 {stats.total} 组。",
            stat_box,
        )
        info.setWordWrap(True)
        stat_layout.addWidget(info)
        self_zong = QLabel(
            "8 个自综卦（上下颠倒后仍是本卦）：" + "、".join(
                self.service.catalog.by_key(k).short_name for k in stats.self_zong_keys
            ),
            stat_box,
        )
        self_zong.setWordWrap(True)
        stat_layout.addWidget(self_zong)
        row = QHBoxLayout()
        for key in stats.self_zong_keys:
            h = self.service.catalog.by_key(key)
            btn = QPushButton(h.short_name, stat_box)
            btn.setToolTip(f"第{h.number}卦 {h.name}")
            btn.clicked.connect(lambda _checked=False, k=key: self.open_hexagram.emit(k))
            row.addWidget(btn)
        row.addStretch(1)
        stat_layout.addLayout(row)
        layout.addWidget(stat_box)
        layout.addStretch(1)
        root.addWidget(scroll, 1)

    def select_hexagram(self, key: str) -> None:
        self.service.catalog.by_key(key)
        idx = self.combo.findData(key)
        if idx >= 0:
            self.combo.setCurrentIndex(idx)
        self.refresh()

    def refresh(self) -> None:
        key = self.combo.currentData()
        if not key:
            return
        for role, target in self.service.relations_for(key).items():
            glyph, name_lbl, key_lbl = self.cards[role]
            glyph.set_hexagram(target)
            name_lbl.setText(f"第{target.number}卦 {target.name}")
            key_lbl.setText(target.key)

    def _open_relation(self, role: str) -> None:
        key = self.combo.currentData()
        if key:
            target = self.service.relations_for(key)[role]
            self.open_hexagram.emit(target.key)
