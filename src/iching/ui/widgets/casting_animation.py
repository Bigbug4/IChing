# -*- coding: utf-8 -*-
"""起卦动画（阶段 7 优化）：三钱翻转、逐爻成象、动爻朱砂光效。

动画只负责「呈现」已经由核心引擎算好的 Reading，绝不重新掷币或改变结果。
基于 QElapsedTimer + QTimer + QPainter 自绘，可随时跳过；测试可用
ICHING_DISABLE_ANIMATION=1 关闭。
"""

from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPolygonF,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from ...core.models import LineValue, Reading
from ..audio.audio_manager import AudioManager
from ..theme import APP_FONT_FAMILY

# 节奏放慢：每爻 1.45s（翻转约 0.78s + 落定展示约 0.67s），
# 总时长约 11s；终帧不自动跳走，由用户确认后进入结果页。
INTRO_MS = 780
TOSS_MS = 1450
SPIN_RATIO = 0.54
FINISH_MS = 1500
HOLD_TICK_MS = 80

DARK_TOP = QColor("#0D1E22")
DARK_BOTTOM = QColor("#071317")
GOLD = QColor("#E4C27B")
GOLD_DIM = QColor("#8E784D")
PAPER = QColor("#F6F2E9")
VERMILION = QColor("#E45745")
COPPER = QColor("#C98A42")
COPPER_DARK = QColor("#8B5526")

LINE_NAMES = ("初爻", "二爻", "三爻", "四爻", "五爻", "上爻")
VALUE_LABELS = {
    LineValue.OLD_YIN: "老阴 6 · 动",
    LineValue.YOUNG_YANG: "少阳 7 · 静",
    LineValue.YOUNG_YIN: "少阴 8 · 静",
    LineValue.OLD_YANG: "老阳 9 · 动",
}


def _coin_faces(value: LineValue) -> tuple[int, int, int]:
    """由爻值反推三枚铜钱的字(2)/背(3)组合，仅用于画面展示。"""
    if value == LineValue.OLD_YIN:
        return (2, 2, 2)
    if value == LineValue.OLD_YANG:
        return (3, 3, 3)
    if value == LineValue.YOUNG_YANG:
        return (2, 2, 3)
    return (2, 3, 3)


class CastingAnimationDialog(QDialog):
    """六爻成卦动画对话框；exec() 结束后由调用方展示结果页。"""

    def __init__(
        self,
        reading: Reading,
        parent: Optional[QWidget] = None,
        audio: Optional[AudioManager] = None,
    ) -> None:
        super().__init__(parent)
        self.reading = reading
        self.coins_mode = reading.casting.method == "coins3"
        self._audio = audio
        self._sound_events: list[tuple[int, str]] = []
        self._sound_index = 0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._clock = QElapsedTimer()
        self._finished_emitted = False

        self.setWindowTitle("卦象推演")
        self.setModal(True)
        self.setFixedSize(540, 660)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addStretch(1)
        bottom = QHBoxLayout()
        bottom.setContentsMargins(26, 0, 26, 20)
        bottom.addStretch(1)
        self.skip_button = QPushButton("跳过动画  Esc", self)
        self.skip_button.setObjectName("animationSkipButton")
        self.skip_button.setStyleSheet(
            "QPushButton { background: rgba(246,242,233,28); color: #E4C27B; "
            "border: 1px solid #8E784D; border-radius: 6px; padding: 7px 16px; }"
            "QPushButton:hover { background: rgba(228,194,123,50); }"
        )
        self.skip_button.setToolTip("按 Esc / 空格立即跳过动画并进入结果页")
        self.skip_button.clicked.connect(self.skip)
        self.view_button = QPushButton("查看解读 (Enter)", self)
        self.view_button.setToolTip("可细看卦象，点击或按 Enter 进入解读结果")
        self.view_button.setObjectName("animationViewButton")
        self.view_button.setStyleSheet(
            "QPushButton { background: #B23A2B; color: #FFFDF8; "
            "border: 1px solid #E45745; border-radius: 6px; padding: 7px 16px; font-weight: 600; }"
            "QPushButton:hover { background: #C44736; }"
        )
        self.view_button.clicked.connect(self.accept)
        self.view_button.hide()
        bottom.addWidget(self.skip_button)
        bottom.addWidget(self.view_button)
        root.addLayout(bottom)

    # ---- 公开接口（测试与调用方） ----

    def start(self) -> None:
        self._sound_events = (
            self._audio.play_timeline([int(v) for v in self.reading.casting.lines])
            if self._audio is not None else []
        )
        self._sound_index = 0
        self._clock.start()
        self._timer.start()
        self.update()

    def skip(self) -> None:
        """立即结束并接受（终止定时器与音效，状态保持为当前 Reading）。"""
        self._timer.stop()
        self.accept()

    def done(self, result: int) -> None:  # noqa: N802
        if self._audio is not None:
            self._audio.stop_sounds()
        super().done(result)

    @property
    def elapsed_ms(self) -> int:
        return self._clock.elapsed() if self._clock.isValid() else 0

    @property
    def total_duration_ms(self) -> int:
        return INTRO_MS + 6 * TOSS_MS + FINISH_MS

    @property
    def current_line(self) -> int:
        """当前正在成卦的爻位（1..6）；动画结束后为 6。"""
        if self.elapsed_ms < INTRO_MS:
            return 0
        return min(6, (self.elapsed_ms - INTRO_MS) // TOSS_MS + 1)

    # ---- 时间线 ----

    def _tick(self) -> None:
        """六爻成象后停留在终帧，等待用户主动确认；仅降低重绘频率保持动爻呼吸光效。"""
        elapsed = self._clock.elapsed()
        if self._audio is not None and self._sound_index < len(self._sound_events):
            while (
                self._sound_index < len(self._sound_events)
                and elapsed >= self._sound_events[self._sound_index][0]
            ):
                self._audio.play_sound(self._sound_events[self._sound_index][1])
                self._sound_index += 1
        if elapsed >= INTRO_MS + 6 * TOSS_MS:
            if not self._finished_emitted:
                self._finished_emitted = True
                self._timer.setInterval(HOLD_TICK_MS)
                self.view_button.setVisible(True)
                self.skip_button.setVisible(False)
            self.update()
            return
        self.update()

    def _font(self, size: int, bold: bool = False) -> QFont:
        font = QFont(APP_FONT_FAMILY.split(",")[0].strip(), size)
        font.setBold(bold)
        return font

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        elapsed = min(self.elapsed_ms, self.total_duration_ms)

        bg = QLinearGradient(0, 0, 0, h)
        bg.setColorAt(0, DARK_TOP)
        bg.setColorAt(1, DARK_BOTTOM)
        painter.fillRect(self.rect(), bg)

        self._draw_bagua_ring(painter, w, h, elapsed)
        self._draw_header(painter, w, elapsed)
        self._draw_coin_stage(painter, w, h, elapsed)
        self._draw_six_lines(painter, w, h, elapsed)
        self._draw_footer(painter, w, h, elapsed)
        painter.end()

    def _draw_bagua_ring(self, painter: QPainter, w: int, h: int, elapsed: int) -> None:
        """缓慢旋转的八卦光环，营造仪式感。"""
        cx, cy = w / 2, h / 2 + 10
        radius = 250
        painter.save()
        painter.translate(cx, cy)
        painter.rotate((elapsed / 90.0) % 360.0)
        glow = QRadialGradient(0, 0, radius + 40)
        glow.setColorAt(0, QColor(228, 194, 123, 16))
        glow.setColorAt(0.75, QColor(228, 194, 123, 6))
        glow.setColorAt(1, QColor(228, 194, 123, 0))
        painter.setBrush(QBrush(glow))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(-radius - 40, -radius - 40, 2 * (radius + 40), 2 * (radius + 40)))

        pen = QPen(QColor(228, 194, 123, 26), 1.0)
        painter.setPen(pen)
        painter.drawEllipse(QRectF(-radius, -radius, 2 * radius, 2 * radius))
        painter.drawEllipse(QRectF(-radius + 22, -radius + 22, 2 * (radius - 22), 2 * (radius - 22)))

        trigrams = ((1, 1, 1), (1, 1, 0), (1, 0, 1), (1, 0, 0),
                    (0, 1, 1), (0, 1, 0), (0, 0, 1), (0, 0, 0))
        for idx, bars in enumerate(trigrams):
            angle = idx * 45 - 90
            painter.save()
            painter.rotate(angle)
            for k, solid in enumerate(bars):
                y = -radius + 11 + k * 7
                pen = QPen(QColor(228, 194, 123, 58), 1.8)
                painter.setPen(pen)
                if solid:
                    painter.drawLine(-11, y, 11, y)
                else:
                    painter.drawLine(-11, y, -3, y)
                    painter.drawLine(3, y, 11, y)
            painter.restore()
        painter.restore()

    def _draw_header(self, painter: QPainter, w: int, elapsed: int) -> None:
        painter.setPen(QColor(228, 194, 123, 228))
        painter.setFont(self._font(20, True))
        painter.drawText(QRectF(0, 26, w, 34), Qt.AlignmentFlag.AlignCenter, "起 卦 · 观 象")
        if elapsed < INTRO_MS:
            hint = "静心思考关注的问题…"
        elif elapsed >= INTRO_MS + 6 * TOSS_MS:
            hint = "六爻既成 · 可细观卦象"
        else:
            idx = min(5, (elapsed - INTRO_MS) // TOSS_MS)
            hint = f"第 {LINE_NAMES[idx]} 成象 · {'三钱落定' if self.coins_mode else '阴阳偶得'}"
        painter.setPen(QColor(246, 242, 233, 170))
        painter.setFont(self._font(12))
        painter.drawText(QRectF(0, 62, w, 22), Qt.AlignmentFlag.AlignCenter, hint)

    def _draw_coin_stage(self, painter: QPainter, w: int, h: int, elapsed: int) -> None:
        """上部舞台：三枚铜钱翻转 → 落定并显示 6/7/8/9。"""
        if elapsed < INTRO_MS:
            self._draw_intro_orb(painter, w, h, elapsed / INTRO_MS)
            return
        if elapsed >= INTRO_MS + 6 * TOSS_MS:
            self._draw_intro_orb(painter, w, h, 1.0)
            painter.setFont(self._font(12, True))
            painter.setPen(QColor(228, 194, 123, 220))
            painter.drawText(QRectF(0, 210, w, 24), Qt.AlignmentFlag.AlignCenter, "六爻成象 · 卦已定")
            return
        toss_elapsed = elapsed - INTRO_MS
        line_idx = min(5, toss_elapsed // TOSS_MS)
        local = toss_elapsed % TOSS_MS
        value = self.reading.casting.lines[line_idx]
        faces = _coin_faces(value)

        cx, cy = w / 2, 172
        spin_progress = min(1.0, local / (TOSS_MS * SPIN_RATIO))
        landed = local >= TOSS_MS * SPIN_RATIO

        # 阶段提示
        painter.setFont(self._font(12, True))
        painter.setPen(QColor(246, 242, 233, 210 if landed else 150))
        stage_text = (
            f"{LINE_NAMES[line_idx]} · {VALUE_LABELS[value]}"
            if landed else f"{LINE_NAMES[line_idx]} · 掷币中…"
        )
        painter.drawText(QRectF(0, 106, w, 24), Qt.AlignmentFlag.AlignCenter, stage_text)

        for i, face in enumerate(faces):
            offset_x = (i - 1) * 82
            if landed:
                x, y, scale_x = cx + offset_x, cy, 1.0
            else:
                # 抛物线 + 3D 翻转：水平宽度按 |cos| 压缩模拟侧立
                arc = math.sin(spin_progress * math.pi)
                x = cx + offset_x * (0.55 + 0.45 * spin_progress)
                y = cy - 44 * arc + (i - 1) * 6 * (1 - spin_progress)
                spin = (1 - spin_progress) * math.pi * (3 + i) + spin_progress * math.pi * 2
                scale_x = max(0.12, abs(math.cos(spin)))

            self._draw_coin(painter, x, y, 28 * scale_x, 28, face if landed or scale_x > 0.45 else 0, landed)

        if landed:
            fade = min(1.0, (local - TOSS_MS * SPIN_RATIO) / 140)
            badge_color = VERMILION if value.is_moving else GOLD_DIM
            painter.setPen(QPen(badge_color, 1.5, Qt.PenStyle.SolidLine))
            painter.setBrush(QBrush(QColor(13, 30, 34, 230)))
            badge = QRectF(cx - 58, 210, 116, 28)
            painter.drawRoundedRect(badge, 14, 14)
            painter.setPen(QColor(badge_color.red(), badge_color.green(), badge_color.blue(), round(255 * fade)))
            painter.setFont(self._font(13, True))
            label = {LineValue.OLD_YIN: "老阴 6 ×", LineValue.OLD_YANG: "老阳 9 ○",
                     LineValue.YOUNG_YANG: "少阳 7", LineValue.YOUNG_YIN: "少阴 8"}[value]
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, label)

    def _draw_intro_orb(self, painter: QPainter, w: int, h: int, progress: float) -> None:
        del h
        cx, cy = w / 2, 172
        r = 34 + 10 * math.sin(progress * math.pi)
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(progress * 180)
        painter.setPen(QPen(GOLD, 2))
        painter.setBrush(QBrush(QColor(246, 242, 233, 230)))
        painter.drawEllipse(QRectF(-r, -r, 2 * r, 2 * r))
        # 用 S 曲线多边形裁出阴半，再用鱼眼点题
        clip = QPainterPath()
        clip.addEllipse(QRectF(-r, -r, 2 * r, 2 * r))
        painter.setClipPath(clip)
        half = r / 2
        points = [QPointF(0, -r)]
        for step in range(1, 17):
            y = -r + (r * step / 16)
            x = -math.sqrt(max(0.0, half * half - (y + half) ** 2))
            points.append(QPointF(x, y))
        for step in range(0, 17):
            y = r * step / 16
            x = math.sqrt(max(0.0, half * half - (y - half) ** 2))
            points.append(QPointF(x, y))
        points.extend([QPointF(-r - 2, r + 2), QPointF(-r - 2, -r - 2)])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(DARK_TOP))
        painter.drawPolygon(QPolygonF(points))
        eye = r * 0.15
        painter.setBrush(QBrush(PAPER))
        painter.drawEllipse(QRectF(-eye, -half - eye, 2 * eye, 2 * eye))
        painter.setBrush(QBrush(DARK_TOP))
        painter.drawEllipse(QRectF(-eye, half - eye, 2 * eye, 2 * eye))
        painter.restore()

    def _draw_coin(self, painter: QPainter, x: float, y: float, rx: float, ry: float,
                   face: int, landed: bool) -> None:
        """古铜钱：外圆、方孔、字/背；rx 收窄模拟翻转侧立。"""
        painter.save()
        if landed:
            glow = QRadialGradient(x, y, 42)
            glow.setColorAt(0, QColor(228, 194, 123, 70))
            glow.setColorAt(1, QColor(228, 194, 123, 0))
            painter.setBrush(QBrush(glow))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(x - 42, y - 42, 84, 84))
        grad = QLinearGradient(x - rx, y - ry, x + rx, y + ry)
        grad.setColorAt(0, COPPER)
        grad.setColorAt(1, COPPER_DARK)
        painter.setBrush(QBrush(grad))
        painter.setPen(QPen(QColor(240, 206, 140, 220), 1.4))
        painter.drawEllipse(QRectF(x - rx, y - ry, 2 * rx, 2 * ry))
        if rx > 9:
            hole = 7 * (rx / 28)
            painter.setBrush(QBrush(DARK_BOTTOM))
            painter.setPen(QPen(QColor(240, 206, 140, 150), 1))
            painter.drawRect(QRectF(x - hole, y - hole, 2 * hole, 2 * hole))
            if face and rx > 20:
                painter.setPen(QColor(255, 238, 196, 220))
                painter.setFont(self._font(10, True))
                painter.drawText(QRectF(x - rx, y - 22, 2 * rx, 12), Qt.AlignmentFlag.AlignCenter,
                                 "字" if face == 2 else "背")
        painter.restore()

    def _draw_six_lines(self, painter: QPainter, w: int, h: int, elapsed: int) -> None:
        """六爻自下而上依次成形；动爻带朱砂脉冲光晕。"""
        top = 255
        row_gap = 44
        line_w = 190
        line_h = 11
        cx = w / 2
        lines = self.reading.casting.lines

        for row, line_no in enumerate(range(6, 0, -1)):
            idx = line_no - 1
            value = lines[idx]
            appear_at = INTRO_MS + idx * TOSS_MS + TOSS_MS * SPIN_RATIO
            if elapsed < appear_at:
                # 未成爻：淡淡的虚位线
                painter.setPen(QPen(QColor(228, 194, 123, 32), 1))
                painter.drawLine(cx - line_w / 2, top + row * row_gap + line_h / 2,
                                 cx + line_w / 2, top + row * row_gap + line_h / 2)
                continue
            age = elapsed - appear_at
            growth = min(1.0, age / 220)
            pulse = 0.5 + 0.5 * math.sin(elapsed / 160.0) if value.is_moving else 0.0
            color = VERMILION if value.is_moving else GOLD
            alpha = round(160 + 95 * growth)

            if value.is_moving:
                halo = QRadialGradient(cx, top + row * row_gap + line_h / 2, 110)
                halo.setColorAt(0, QColor(228, 87, 69, round(48 + 42 * pulse)))
                halo.setColorAt(1, QColor(228, 87, 69, 0))
                painter.setBrush(QBrush(halo))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QRectF(cx - 110, top + row * row_gap - 48, 220, 108))

            half = (line_w / 2) * growth
            y = top + row * row_gap
            pen = QPen(QColor(color.red(), color.green(), color.blue(), alpha),
                       6 + (2 * pulse if value.is_moving else 0), Qt.PenStyle.SolidLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            if value.is_yang:
                painter.drawLine(cx - half, y + line_h / 2, cx + half, y + line_h / 2)
            else:
                gap = 24
                seg = (line_w - gap) / 2 * growth
                painter.drawLine(cx - half, y + line_h / 2, cx - gap / 2 * growth, y + line_h / 2)
                painter.drawLine(cx + gap / 2 * growth, y + line_h / 2, cx + half, y + line_h / 2)

            # 爻名与动标记
            painter.setFont(self._font(11))
            painter.setPen(QColor(246, 242, 233, round(150 * growth)))
            painter.drawText(QRectF(cx + line_w / 2 + 14, y - 4, 86, 20),
                             Qt.AlignmentFlag.AlignVCenter, LINE_NAMES[idx])
            if value.is_moving and growth > 0.6:
                painter.setPen(QColor(VERMILION.red(), VERMILION.green(), VERMILION.blue(), 235))
                painter.setFont(self._font(12, True))
                painter.drawText(QRectF(cx - line_w / 2 - 42, y - 4, 34, 20),
                                 Qt.AlignmentFlag.AlignVCenter, "动")

        if elapsed >= INTRO_MS + 6 * TOSS_MS:
            alpha = min(1.0, (elapsed - INTRO_MS - 6 * TOSS_MS) / 320)
            p = self.reading.primary
            painter.setFont(self._font(18, True))
            painter.setPen(QColor(228, 194, 123, round(255 * alpha)))
            painter.drawText(QRectF(0, 520, w, 30), Qt.AlignmentFlag.AlignCenter,
                             f"第{p.number}卦  {p.name}")
            changed = self.reading.changed
            painter.setFont(self._font(12))
            painter.setPen(QColor(246, 242, 233, round(180 * alpha)))
            painter.drawText(QRectF(0, 550, w, 22), Qt.AlignmentFlag.AlignCenter,
                             f"之卦：{changed.name if changed else '无（静卦）'}")

    def _draw_footer(self, painter: QPainter, w: int, h: int, elapsed: int) -> None:
        if elapsed >= INTRO_MS + 6 * TOSS_MS:
            painter.setPen(QColor(228, 194, 123, 200))
            painter.setFont(self._font(11))
            painter.drawText(QRectF(0, h - 76, w, 20), Qt.AlignmentFlag.AlignCenter,
                             "可细看卦象，按 Enter 或点击「查看解读」进入结果")
        painter.setPen(QColor(246, 242, 233, 120))
        painter.setFont(self._font(11))
        painter.drawText(QRectF(0, h - 54, w, 20), Qt.AlignmentFlag.AlignCenter,
                         "娱乐与文化参考 · 非科学决策依据")

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.skip()
            return
        super().keyPressEvent(event)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self.start()
