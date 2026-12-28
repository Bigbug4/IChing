package com.bigbug4.iching.ui.components

import androidx.compose.foundation.Canvas
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * 六爻图（自下而上）：6=老阴、7=少阳、8=少阴、9=老阳。
 * 动爻以朱砂色高亮并在左侧标注动点；纯 Canvas 绘制，不依赖特殊字形。
 */
@Composable
fun HexagramDiagram(
    lineValues: List<Int>,
    modifier: Modifier = Modifier,
    lineColor: Color,
    movingColor: Color,
    strokeWidth: Dp = 11.dp,
    movingDot: Boolean = true,
) {
    Canvas(modifier = modifier) {
        if (lineValues.size != 6) return@Canvas
        val stroke = strokeWidth.toPx()
        val totalHeight = size.height
        val rowHeight = totalHeight / 6f
        val usableWidth = size.width * 0.72f
        val startX = (size.width - usableWidth) / 2f
        val corner = CornerRadius(stroke / 2f, stroke / 2f)
        val gap = usableWidth * 0.24f
        val segment = (usableWidth - gap) / 2f

        // 第 0 行绘制上爻（索引 5），第 5 行绘制初爻（索引 0）
        for (row in 0 until 6) {
            val value = lineValues[5 - row]
            val isYang = value == 7 || value == 9
            val isMoving = value == 6 || value == 9
            val color = if (isMoving) movingColor else lineColor
            val centerY = row * rowHeight + rowHeight / 2f
            val top = centerY - stroke / 2f

            if (isYang) {
                drawRoundRect(
                    color = color,
                    topLeft = Offset(startX, top),
                    size = Size(usableWidth, stroke),
                    cornerRadius = corner,
                )
            } else {
                drawRoundRect(
                    color = color,
                    topLeft = Offset(startX, top),
                    size = Size(segment, stroke),
                    cornerRadius = corner,
                )
                drawRoundRect(
                    color = color,
                    topLeft = Offset(startX + segment + gap, top),
                    size = Size(segment, stroke),
                    cornerRadius = corner,
                )
            }
            if (isMoving && movingDot) {
                drawCircle(
                    color = movingColor,
                    radius = stroke * 0.22f,
                    center = Offset(startX - stroke * 0.9f, centerY),
                )
            }
        }
    }
}

/** 宫格里的卦象小图标（用于列表/紧凑区域）。 */
@Composable
fun MiniHexagram(
    lineValues: List<Int>,
    modifier: Modifier = Modifier,
    lineColor: Color,
    movingColor: Color,
) {
    HexagramDiagram(
        lineValues = lineValues,
        modifier = modifier,
        lineColor = lineColor,
        movingColor = movingColor,
        strokeWidth = 3.dp,
        movingDot = false,
    )
}

/** 阴/阳静态爻的圆角条，用于图例。 */
@Composable
fun LegendBar(color: Color, yang: Boolean, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val h = size.height
        val w = size.width
        val radius = CornerRadius(h / 2f, h / 2f)
        if (yang) {
            drawRoundRect(color, Offset.Zero, Size(w, h), radius)
        } else {
            val gap = w * 0.24f
            val seg = (w - gap) / 2f
            drawRoundRect(color, Offset.Zero, Size(seg, h), radius)
            drawRoundRect(color, Offset(seg + gap, 0f), Size(seg, h), radius)
        }
    }
}

/** 五行取象以外的细线圆环装饰（图例或占位）。 */
@Composable
fun RingDecoration(color: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val stroke = 2.dp.toPx()
        drawCircle(color = color, radius = size.minDimension / 2f - stroke, style = Stroke(stroke))
    }
}
