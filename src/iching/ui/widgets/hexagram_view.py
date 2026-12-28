# -*- coding: utf-8 -*-
"""六爻卦象绘制与 Unicode 卦符映射。"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from ...core.models import Hexagram

UNICODE_HEXAGRAM_BASE = 0x4DC0  # U+4DC0 ䷀ = 第 1 卦乾为天（按文王卦序）


def hexagram_symbol(number: int) -> str:
    """返回文王卦序对应的 Unicode 六爻卦符（1..64）。"""
    if not 1 <= number <= 64:
        raise ValueError(f"卦序须在 1..64: {number}")
    return chr(UNICODE_HEXAGRAM_BASE + number - 1)


class HexagramGlyph(QWidget):
    """紧凑型六爻符号（自绘，不依赖 U+4DC0 字体字形）。"""

    def __init__(self, hexagram: Optional[Hexagram] = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._hexagram = hexagram
        self.setFixedSize(48, 88)

    def set_hexagram(self, hexagram: Optional[Hexagram]) -> None:
        self._hexagram = hexagram
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        del event
        if self._hexagram is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#2B2823"), 5, Qt.PenStyle.SolidLine))
        row_h = 13
        top = 6
        x0, x1 = 4, 44
        mid = (x0 + x1) / 2
        gap = 5
        for row in range(6):
            bit = int(self._hexagram.key[row])
            y = top + row * row_h + row_h / 2
            if bit == 1:
                painter.drawLine(int(x0), int(y), int(x1), int(y))
            else:
                painter.drawLine(int(x0), int(y), int(mid - gap), int(y))
                painter.drawLine(int(mid + gap), int(y), int(x1), int(y))


class HexagramDiagram(QWidget):
    """自上而下绘制六爻：阳爻整线、阴爻断线，动爻以朱砂色与 ○/× 标记。"""

    def __init__(
        self,
        hexagram: Optional[Hexagram] = None,
        moving_positions: tuple[int, ...] = (),
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._hexagram = hexagram
        self._moving = set(moving_positions)
        self.setMinimumSize(170, 206)

    def set_data(self, hexagram: Optional[Hexagram], moving_positions: tuple[int, ...] = ()) -> None:
        self._hexagram = hexagram
        self._moving = set(moving_positions)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt API
        return QSize(190, 220)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        del event
        if self._hexagram is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        row_h = max(24, (h - 16) // 6)
        top = 8
        ink = QColor("#2B2823")
        accent = QColor("#B23A2B")
        label_color = QColor("#6C6558")
        x0, x1 = 56, w - 30
        mid = (x0 + x1) / 2
        gap = 12
        thickness = 7

        painter.setFont(self.font())
        for row in range(6):
            line_no = 6 - row  # 最上行为上爻(6)，最下行为初爻(1)
            y = top + row * row_h + row_h / 2
            bit = int(self._hexagram.key[6 - line_no])
            is_moving = line_no in self._moving
            color = accent if is_moving else ink
            label = Hexagram.line_label(self._hexagram.line_text(line_no))
            painter.setPen(label_color)
            painter.drawText(4, int(y - thickness), 48, int(thickness * 2 + 4),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, label)

            pen = QPen(color, thickness, Qt.PenStyle.SolidLine)
            painter.setPen(pen)
            if bit == 1:
                painter.drawLine(int(x0), int(y), int(x1), int(y))
            else:
                painter.drawLine(int(x0), int(y), int(mid - gap), int(y))
                painter.drawLine(int(mid + gap), int(y), int(x1), int(y))

            if is_moving:
                mark = "○" if bit == 1 else "×"  # 老阳○、老阴×
                painter.setPen(accent)
                painter.drawText(int(x1) + 4, int(y - 10), 20, 20,
                                 Qt.AlignmentFlag.AlignVCenter, mark)
