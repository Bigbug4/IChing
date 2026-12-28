package com.bigbug4.iching.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/** 与桌面版 theme.py 对齐的东方配色：宣纸底、墨色字、朱砂强调、黛青辅助。 */
object IChingColors {
    val Paper = Color(0xFFF6F2E9)
    val Surface = Color(0xFFFFFDF8)
    val SurfaceAlt = Color(0xFFF1EBDD)
    val Border = Color(0xFFDCD2BE)
    val Ink = Color(0xFF2B2823)
    val Muted = Color(0xFF6C6558)
    val Cinnabar = Color(0xFFB23A2B)
    val CinnabarDeep = Color(0xFF932F22)
    val Indigo = Color(0xFF2F5D62)
    val Gold = Color(0xFFC9A25D)

    val DarkPaper = Color(0xFF1E1B17)
    val DarkSurface = Color(0xFF2A251F)
    val DarkSurfaceAlt = Color(0xFF342E26)
    val DarkBorder = Color(0xFF4A4237)
    val DarkInk = Color(0xFFF2ECDF)
    val DarkMuted = Color(0xFFB3A896)
    val DarkCinnabar = Color(0xFFE07361)
    val DarkIndigo = Color(0xFF7FB2B6)
}

private val LightScheme = lightColorScheme(
    primary = IChingColors.Cinnabar,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFF3D9D2),
    onPrimaryContainer = Color(0xFF5A1B12),
    secondary = IChingColors.Indigo,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD6E7E8),
    onSecondaryContainer = Color(0xFF16383B),
    background = IChingColors.Paper,
    onBackground = IChingColors.Ink,
    surface = IChingColors.Surface,
    onSurface = IChingColors.Ink,
    surfaceVariant = IChingColors.SurfaceAlt,
    onSurfaceVariant = IChingColors.Muted,
    outline = IChingColors.Border,
    outlineVariant = Color(0xFFE8E0D0),
)

private val DarkScheme = darkColorScheme(
    primary = IChingColors.DarkCinnabar,
    onPrimary = Color(0xFF3B0D08),
    primaryContainer = Color(0xFF5C2119),
    onPrimaryContainer = Color(0xFFFFDAD3),
    secondary = IChingColors.DarkIndigo,
    onSecondary = Color(0xFF0D2C2E),
    secondaryContainer = Color(0xFF26484B),
    onSecondaryContainer = Color(0xFFD0ECEE),
    background = IChingColors.DarkPaper,
    onBackground = IChingColors.DarkInk,
    surface = IChingColors.DarkSurface,
    onSurface = IChingColors.DarkInk,
    surfaceVariant = IChingColors.DarkSurfaceAlt,
    onSurfaceVariant = IChingColors.DarkMuted,
    outline = IChingColors.DarkBorder,
    outlineVariant = Color(0xFF3A332A),
)

private val IChingTypography = Typography(
    headlineLarge = TextStyle(fontSize = 28.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp),
    headlineMedium = TextStyle(fontSize = 22.sp, fontWeight = FontWeight.Bold),
    titleLarge = TextStyle(fontSize = 20.sp, fontWeight = FontWeight.SemiBold),
    titleMedium = TextStyle(fontSize = 16.sp, fontWeight = FontWeight.SemiBold),
    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 26.sp),
    bodyMedium = TextStyle(fontSize = 14.sp, lineHeight = 22.sp),
    labelLarge = TextStyle(fontSize = 14.sp, fontWeight = FontWeight.Medium),
    labelSmall = TextStyle(fontSize = 11.sp),
)

@Composable
fun IChingTheme(
    darkTheme: Boolean = false,
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkScheme else LightScheme,
        typography = IChingTypography,
        content = content,
    )
}
