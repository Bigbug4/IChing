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

from ....services.learning import LEARNING_DISCLAIMER

SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("一、阴阳与爻", (
        "《易经》以阳爻（—）与阴爻（--）为基本符号。阳爻称「九」，阴爻称「六」。",
        "六爻自下而上依次为：初、二、三、四、五、上。初/上爻把位置放在前（初九、上六），"
        "二至五爻把九六放在前（九二、六五）。",
        "三枚铜钱起卦时，字=2、背=3，三钱之和得 6/7/8/9：6 老阴、7 少阳、8 少阴、9 老阳；"
        "老阴与老阳为动爻。此处为通行起卦法说明，本学习模块不执行起卦。",
    )),
    ("二、八卦（三爻）", (
        "三爻自下而上叠成八卦，口诀：乾三连、坤六断、震仰盂、艮覆碗、离中虚、坎中满、兑上缺、巽下断。",
        "通行象征：乾为天、坤为地、震为雷、巽为风、坎为水、离为火、艮为山、兑为泽。",
        "二进制编码约定：阳=1、阴=0，六位 key 按「上爻→初爻」书写，例如乾 111111、坤 000000。",
    )),
    ("三、六十四卦如何生成", (
        "八卦两两相叠：上卦 + 下卦，共 8 × 8 = 64 卦。例如乾上坤下为「天地否」，坤上乾下为「地天泰」。",
        "本软件采用文王卦序（第 1 卦乾为天至第 64 卦火水未济），与纯二进制升序不同；"
        "阅读器可按卦序、卦名、二进制 key、上下卦与关键词检索。",
        "经文（卦辞、爻辞、用九用六）与白话、关键词分栏展示并各自标注来源，不混排为新权威结论。",
    )),
    ("四、错卦、综卦与互卦", (
        "错卦（旁通）：六爻阴阳全部反转，如乾 111111 ↔ 坤 000000，共 32 对。",
        "综卦（覆卦）：整卦上下颠倒，如泰 ↔ 否；乾、坤、坎、离、颐、大过、中孚、小过 8 卦「自综」，"
        "其余 56 卦构成 28 对综卦。",
        "互卦：取本卦二、三、四爻为下互，三、四、五爻为上互，合成的新卦，常用于观察内在结构。",
        "以上关系均由卦象变换引擎实时计算，不使用手写关系表。",
    )),
    ("五、关于方位与其他模型", (
        "先后天八卦方位存在不同口径；工作区两份 PDF 的数理/方位模型尚未完成人工核对，"
        "本版本刻意不纳入学习内容（标注「待核」），避免把未经校验的推演当作定论。",
    )),
)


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
