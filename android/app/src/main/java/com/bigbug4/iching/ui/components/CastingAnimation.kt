package com.bigbug4.iching.ui.components

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.bigbug4.iching.audio.AudioManager
import com.bigbug4.iching.audio.soundEvents
import com.bigbug4.iching.model.ReadingDto
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.sin

// 与桌面版同一时间线：起势 0.78s + 每爻 1.45s（翻转 0.78s + 展示 0.67s）+ 终帧淡入 1.5s
internal const val INTRO_MS = 780L
internal const val TOSS_MS = 1450L
internal const val FLIP_MS = 780L
internal const val FINISH_FADE_MS = 1500L
internal const val TOTAL_TOSS_MS = 6 * TOSS_MS
internal const val ANIMATION_TOTAL_MS = INTRO_MS + TOTAL_TOSS_MS + FINISH_FADE_MS

private val BG_TOP = Color(0xFF221D17)
private val BG_BOTTOM = Color(0xFF100E0B)
private val GOLD = Color(0xFFE2BE7A)
private val PAPER = Color(0xFFF6F2E9)
private val CINNABAR = Color(0xFFE05A44)
private val COPPER_LIGHT = Color(0xFFD9B271)
private val COPPER_DARK = Color(0xFF8C6A37)
private val INK_DARK = Color(0xFF191512)

private val TRIGRAMS = arrayOf(
    intArrayOf(1, 1, 1), // 乾
    intArrayOf(1, 1, 0), // 兑
    intArrayOf(1, 0, 1), // 离
    intArrayOf(1, 0, 0), // 震
    intArrayOf(0, 1, 1), // 巽
    intArrayOf(0, 1, 0), // 坎
    intArrayOf(0, 0, 1), // 艮
    intArrayOf(0, 0, 0), // 坤
)

internal fun lineValueName(value: Int): String = when (value) {
    6 -> "老阴 6 · 动"
    7 -> "少阳 7 · 静"
    8 -> "少阴 8 · 静"
    9 -> "老阳 9 · 动"
    else -> ""
}

internal fun phaseHint(elapsedMs: Long, reading: ReadingDto): String {
    if (elapsedMs < INTRO_MS) return "凝神静气，诚心问易…"
    val tossElapsed = elapsedMs - INTRO_MS
    if (tossElapsed >= TOTAL_TOSS_MS) {
        return if (elapsedMs >= ANIMATION_TOTAL_MS) "六爻既成，卦象已定" else "卦象将成…"
    }
    val lineIndex = (tossElapsed / TOSS_MS).toInt().coerceIn(0, 5)
    val within = tossElapsed - lineIndex * TOSS_MS
    return if (within < FLIP_MS) {
        "第 ${lineIndex + 1} 爻 · 铜钱翻转中…"
    } else {
        val value = reading.casting.lines.getOrElse(lineIndex) { 7 }
        "第 ${lineIndex + 1} 爻 · ${lineValueName(value)}"
    }
}

@Composable
fun CastingAnimationScreen(
    reading: ReadingDto,
    onFinished: () -> Unit,
    onSkip: () -> Unit,
    audio: AudioManager? = null,
) {
    var elapsed by remember { mutableLongStateOf(0L) }
    val textMeasurer = rememberTextMeasurer()
    val events = remember(reading) { soundEvents(reading.casting.lines) }
    BackHandler {
        audio?.stopSounds()
        onSkip()
    }
    DisposableEffect(Unit) {
        onDispose { audio?.stopSounds() }
    }

    LaunchedEffect(Unit) {
        var startNanos = 0L
        var soundIndex = 0
        withFrameNanos { startNanos = it }
        while (true) {
            withFrameNanos { now ->
                val ms = ((now - startNanos) / 1_000_000L).coerceAtLeast(0L)
                elapsed = ms
                while (soundIndex < events.size && ms >= events[soundIndex].offsetMs) {
                    audio?.play(events[soundIndex].name)
                    soundIndex += 1
                }
            }
        }
    }

    val isFinal = elapsed >= ANIMATION_TOTAL_MS
    val primary = reading.primary
    val changed = reading.changed

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(Brush.verticalGradient(listOf(BG_TOP, BG_BOTTOM))),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
            Canvas(modifier = Modifier.fillMaxSize()) {
                drawRect(brush = Brush.verticalGradient(listOf(BG_TOP, BG_BOTTOM)))
                val center = Offset(size.width / 2f, size.height * 0.46f)
                val glow = Brush.radialGradient(
                    colors = listOf(GOLD.copy(alpha = 0.14f), Color.Transparent),
                    center = center,
                    radius = size.minDimension * 0.75f,
                )
                drawRect(brush = glow)

                if (elapsed < INTRO_MS) {
                    val p = (elapsed / INTRO_MS.toFloat()).coerceIn(0f, 1f)
                    drawBaguaRing(
                        center = center,
                        radius = size.minDimension * 0.34f,
                        rotationDeg = p * 60f,
                        alpha = min(1f, p * 2.5f),
                        textMeasurer = textMeasurer,
                    )
                    drawTaiji(
                        center = center,
                        radius = size.minDimension * 0.17f * (0.86f + 0.14f * sin(p * PI).toFloat()),
                        rotationDeg = p * 90f,
                        alpha = min(1f, p * 2.5f),
                    )
                } else if (elapsed < ANIMATION_TOTAL_MS) {
                    val tossElapsed = elapsed - INTRO_MS
                    val completed = (tossElapsed / TOSS_MS).toInt().coerceIn(0, 6)
                    val currentIndex = (tossElapsed / TOSS_MS).toInt().coerceIn(0, 5)
                    val within = tossElapsed - currentIndex * TOSS_MS
                    val currentLanded = within >= FLIP_MS

                    drawBaguaRing(
                        center = center,
                        radius = size.minDimension * 0.36f,
                        rotationDeg = tossElapsed / 90f,
                        alpha = 0.55f,
                        textMeasurer = textMeasurer,
                    )
                    val revealed = completed + if (currentLanded && completed < 6) 1 else 0
                    drawHexagramLines(
                        lines = reading.casting.lines,
                        revealedCount = revealed.coerceAtMost(6),
                        center = Offset(size.width / 2f, size.height * 0.50f),
                        lineWidth = min(size.width * 0.46f, 210.dp.toPx()),
                        thickness = 13.dp.toPx(),
                        spacing = 31.dp.toPx(),
                        activeColor = CINNABAR,
                        idleColor = PAPER,
                        glowPulse = (sin(elapsed / 160.0) + 1.0).toFloat() / 2f,
                        textMeasurer = textMeasurer,
                    )
                    if (completed < 6) {
                        drawCoins(
                            lineValue = reading.casting.lines.getOrElse(currentIndex) { 7 },
                            progress = (within / FLIP_MS.toFloat()).coerceIn(0f, 1f),
                            center = Offset(size.width / 2f, size.height * 0.82f),
                            radius = 29.dp.toPx(),
                            spread = min(size.width * 0.22f, 100.dp.toPx()),
                            textMeasurer = textMeasurer,
                        )
                    }
                } else {
                    drawBaguaRing(
                        center = center,
                        radius = size.minDimension * 0.40f,
                        rotationDeg = elapsed / 120f,
                        alpha = 0.45f,
                        textMeasurer = textMeasurer,
                    )
                    drawHexagramLines(
                        lines = reading.casting.lines,
                        revealedCount = 6,
                        center = Offset(size.width / 2f, size.height * 0.49f),
                        lineWidth = min(size.width * 0.52f, 230.dp.toPx()),
                        thickness = 17.dp.toPx(),
                        spacing = 37.dp.toPx(),
                        activeColor = CINNABAR,
                        idleColor = PAPER,
                        glowPulse = (sin(elapsed / 220.0) + 1.0).toFloat() / 2f,
                        textMeasurer = textMeasurer,
                    )
                    val fade = ((elapsed - ANIMATION_TOTAL_MS) / 400f).coerceIn(0f, 1f)
                    drawCircle(
                        color = GOLD.copy(alpha = 0.10f * fade),
                        radius = size.minDimension * 0.42f,
                        center = center,
                        style = Stroke(1.5.dp.toPx()),
                    )
                }
            }
            Text(
                text = if (elapsed < INTRO_MS) "诚心问易" else "三枚铜钱 · 六爻成象",
                style = MaterialTheme.typography.labelLarge,
                color = PAPER.copy(alpha = 0.72f),
                modifier = Modifier.align(Alignment.TopCenter).padding(top = 28.dp),
            )
        }

        Column(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 28.dp, vertical = 22.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (isFinal) {
                Text(
                    text = "第${primary.number}卦  ${primary.name}",
                    style = MaterialTheme.typography.headlineMedium,
                    color = PAPER,
                    textAlign = TextAlign.Center,
                )
                Text(
                    text = if (changed != null) "之卦：${changed.name}" else "之卦：无（静卦）",
                    style = MaterialTheme.typography.bodyMedium,
                    color = PAPER.copy(alpha = 0.72f),
                    textAlign = TextAlign.Center,
                )
                Spacer(Modifier.height(6.dp))
                Button(
                    onClick = onFinished,
                    modifier = Modifier.fillMaxWidth().height(50.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = CINNABAR, contentColor = Color.White),
                ) {
                    Text("查看解读", style = MaterialTheme.typography.titleMedium)
                }
            } else {
                Text(
                    text = phaseHint(elapsed, reading),
                    style = MaterialTheme.typography.titleMedium,
                    color = PAPER,
                    textAlign = TextAlign.Center,
                )
                Text(
                    text = "动画只呈现已算好的结果，不会重新掷币",
                    style = MaterialTheme.typography.labelSmall,
                    color = PAPER.copy(alpha = 0.55f),
                    textAlign = TextAlign.Center,
                )
                OutlinedButton(
                    onClick = onSkip,
                    modifier = Modifier.fillMaxWidth().height(46.dp),
                ) {
                    Text("跳过动画", color = PAPER.copy(alpha = 0.85f))
                }
            }
        }
    }
}

private fun DrawScope.drawBaguaRing(
    center: Offset,
    radius: Float,
    rotationDeg: Float,
    alpha: Float,
    textMeasurer: TextMeasurer,
) {
    del(textMeasurer)
    drawCircle(
        color = GOLD.copy(alpha = 0.22f * alpha),
        radius = radius,
        center = center,
        style = Stroke(1.5.dp.toPx()),
    )
    drawCircle(
        color = GOLD.copy(alpha = 0.12f * alpha),
        radius = radius * 0.80f,
        center = center,
        style = Stroke(1.2.dp.toPx()),
    )
    val barLength = radius * 0.26f
    val barThickness = radius * 0.040f
    val baseRadius = radius * 0.66f
    for (index in TRIGRAMS.indices) {
        val angleDeg = index * 45f - 90f + rotationDeg
        val angleRad = angleDeg * PI.toFloat() / 180f
        val dir = Offset(cos(angleRad), sin(angleRad))
        val trigram = TRIGRAMS[index]
        for (k in trigram.indices) {
            val r = baseRadius + k * barThickness * 1.9f
            val barCenter = center + dir * r
            drawTrigramBar(
                center = barCenter,
                angleDeg = angleDeg + 90f,
                length = barLength,
                thickness = barThickness,
                yang = trigram[k] == 1,
                color = GOLD.copy(alpha = 0.58f * alpha),
            )
        }
    }
}

private fun DrawScope.drawTrigramBar(
    center: Offset,
    angleDeg: Float,
    length: Float,
    thickness: Float,
    yang: Boolean,
    color: Color,
) {
    rotate(degrees = angleDeg, pivot = center) {
        val corner = CornerRadius(thickness / 2f, thickness / 2f)
        val left = center.x - length / 2f
        val top = center.y - thickness / 2f
        if (yang) {
            drawRoundRect(color, Offset(left, top), Size(length, thickness), corner)
        } else {
            val gap = length * 0.24f
            val seg = (length - gap) / 2f
            drawRoundRect(color, Offset(left, top), Size(seg, thickness), corner)
            drawRoundRect(color, Offset(left + seg + gap, top), Size(seg, thickness), corner)
        }
    }
}

private fun DrawScope.drawTaiji(center: Offset, radius: Float, rotationDeg: Float, alpha: Float) {
    drawCircle(color = PAPER.copy(alpha = alpha), radius = radius, center = center)
    drawCircle(
        color = GOLD.copy(alpha = alpha),
        radius = radius,
        center = center,
        style = Stroke(2.dp.toPx()),
    )
    rotate(degrees = rotationDeg, pivot = center) {
        val r = radius
        val path = Path().apply {
            moveTo(center.x, center.y - r)
            arcTo(
                rect = Rect(center.x - r, center.y - r, center.x + r, center.y + r),
                startAngleDegrees = -90f,
                sweepAngleDegrees = 180f,
                forceMoveTo = false,
            )
            arcTo(
                rect = Rect(center.x - r / 2f, center.y, center.x + r / 2f, center.y + r),
                startAngleDegrees = 90f,
                sweepAngleDegrees = 180f,
                forceMoveTo = false,
            )
            arcTo(
                rect = Rect(center.x - r / 2f, center.y - r, center.x + r / 2f, center.y),
                startAngleDegrees = 90f,
                sweepAngleDegrees = -180f,
                forceMoveTo = false,
            )
            close()
        }
        drawPath(path, INK_DARK.copy(alpha = alpha))
        drawCircle(
            color = INK_DARK.copy(alpha = alpha),
            radius = r * 0.14f,
            center = Offset(center.x, center.y - r / 2f),
        )
        drawCircle(
            color = PAPER.copy(alpha = alpha),
            radius = r * 0.14f,
            center = Offset(center.x, center.y + r / 2f),
        )
    }
}

internal fun DrawScope.drawHexagramLines(
    lines: List<Int>,
    revealedCount: Int,
    center: Offset,
    lineWidth: Float,
    thickness: Float,
    spacing: Float,
    activeColor: Color,
    idleColor: Color,
    glowPulse: Float,
    textMeasurer: TextMeasurer,
) {
    val bottomY = center.y + spacing * 2.5f
    val corner = CornerRadius(thickness / 2f, thickness / 2f)
    val gap = lineWidth * 0.22f
    val segment = (lineWidth - gap) / 2f
    val left = center.x - lineWidth / 2f
    for (index in 0 until 6) {
        val y = bottomY - index * spacing
        if (index >= revealedCount) {
            // 尚未成形的爻位：淡虚线占位
            drawRoundRect(
                color = PAPER.copy(alpha = 0.08f),
                topLeft = Offset(left, y - thickness * 0.30f),
                size = Size(lineWidth, thickness * 0.60f),
                cornerRadius = corner,
            )
            continue
        }
        val value = lines.getOrElse(index) { 7 }
        val isYang = value == 7 || value == 9
        val isMoving = value == 6 || value == 9
        val color = if (isMoving) activeColor else idleColor
        if (isMoving) {
            val glowAlpha = 0.16f + 0.20f * glowPulse
            drawRoundRect(
                color = activeColor.copy(alpha = glowAlpha),
                topLeft = Offset(left - thickness * 0.7f, y - thickness * 1.05f),
                size = Size(lineWidth + thickness * 1.4f, thickness * 2.1f),
                cornerRadius = CornerRadius(thickness * 1.1f, thickness * 1.1f),
            )
        }
        if (isYang) {
            drawRoundRect(color, Offset(left, y - thickness / 2f), Size(lineWidth, thickness), corner)
        } else {
            drawRoundRect(color, Offset(left, y - thickness / 2f), Size(segment, thickness), corner)
            drawRoundRect(color, Offset(left + segment + gap, y - thickness / 2f), Size(segment, thickness), corner)
        }
        drawText(
            textMeasurer = textMeasurer,
            text = value.toString(),
            topLeft = Offset(left + lineWidth + 12.dp.toPx(), y - 9.dp.toPx()),
            style = TextStyle(
                color = if (isMoving) activeColor else GOLD.copy(alpha = 0.75f),
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium,
            ),
        )
    }
}

internal fun DrawScope.drawCoins(
    lineValue: Int,
    progress: Float,
    center: Offset,
    radius: Float,
    spread: Float,
    textMeasurer: TextMeasurer,
) {
    val backCount = (lineValue - 6).coerceIn(0, 3)
    for (k in 0 until 3) {
        val cx = center.x + (k - 1) * spread
        val baseY = center.y
        val finalBack = k < backCount
        val t = progress.coerceIn(0f, 1f)
        val arc = sin(t * PI).toFloat() * radius * 3.2f
        val y = baseY - arc
        val angle = t * 4f * PI.toFloat() + k * 0.7f
        val scaleX = if (t >= 1f) 1f else abs(cos(angle)).coerceIn(0.12f, 1f)
        val showBack = if (t >= 1f) finalBack else if (cos(angle) >= 0f) finalBack else !finalBack
        val w = radius * 2f * scaleX

        // 落定后的底部投影
        if (t >= 1f) {
            drawOval(
                color = Color.Black.copy(alpha = 0.30f),
                topLeft = Offset(cx - radius * 0.85f, baseY + radius * 0.86f),
                size = Size(radius * 1.7f, radius * 0.34f),
            )
        }
        drawOval(
            brush = Brush.radialGradient(
                colors = listOf(COPPER_LIGHT, COPPER_DARK),
                center = Offset(cx, y - radius * 0.25f),
                radius = radius * 1.3f,
            ),
            topLeft = Offset(cx - w / 2f, y - radius),
            size = Size(w, radius * 2f),
        )
        drawOval(
            color = GOLD.copy(alpha = 0.85f),
            topLeft = Offset(cx - w / 2f, y - radius),
            size = Size(w, radius * 2f),
            style = Stroke(2.dp.toPx()),
        )
        // 方孔
        val hole = radius * 0.36f
        drawRect(
            color = INK_DARK,
            topLeft = Offset(cx - hole * scaleX, y - hole),
            size = Size(hole * 2f * scaleX, hole * 2f),
        )
        drawRect(
            color = GOLD.copy(alpha = 0.55f),
            topLeft = Offset(cx - hole * scaleX, y - hole),
            size = Size(hole * 2f * scaleX, hole * 2f),
            style = Stroke(1.dp.toPx()),
        )
        // 字/背 标识在方孔下方；侧立时隐藏
        if (scaleX > 0.55f) {
            val label = if (showBack) "背" else "字"
            drawText(
                textMeasurer = textMeasurer,
                text = label,
                topLeft = Offset(cx - 5.dp.toPx() * scaleX, y + hole + 1.dp.toPx()),
                style = TextStyle(
                    color = INK_DARK.copy(alpha = 0.85f),
                    fontSize = 8.sp,
                    fontWeight = FontWeight.Bold,
                ),
            )
        }
    }
}

private fun del(textMeasurer: TextMeasurer) {
    // 保留参数便于后续在八卦环内绘制卦名；当前不绘制文字
    textMeasurer.hashCode()
}
