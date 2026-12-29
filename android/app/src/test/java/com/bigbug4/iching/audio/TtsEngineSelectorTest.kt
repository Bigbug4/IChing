package com.bigbug4.iching.audio

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Locale

/** JVM 单测：系统语音引擎排序与中文区域判断（不依赖 Android Framework）。 */
class TtsEngineSelectorTest {

    @Test
    fun orderEngines_prefersGeneralChineseEnginesBeforeOemDefaults() {
        val input = listOf(
            TtsEngineCandidate("com.coloros.tts", "ColorOS 语音合成"),
            TtsEngineCandidate("com.android.tts", "系统文字转语音"),
            TtsEngineCandidate("com.google.android.tts", "Google 文字转语音"),
            TtsEngineCandidate("com.iflytek.speechsuite", "讯飞语音引擎"),
        )
        val ordered = orderEngines(input).map { it.packageName }
        assertEquals(
            listOf(
                "com.google.android.tts",
                "com.iflytek.speechsuite",
                "com.coloros.tts",
                "com.android.tts",
            ),
            ordered,
        )
    }

    @Test
    fun chineseLocales_coverSimplifiedAndRegionalVariants() {
        assertTrue(CHINESE_LOCALES.contains(Locale.SIMPLIFIED_CHINESE))
        assertTrue(CHINESE_LOCALES.contains(Locale.CHINESE))
        assertTrue(isChineseLocale(Locale.forLanguageTag("zh-HK")))
        assertTrue(isChineseLocale(Locale.forLanguageTag("zh-TW")))
        assertFalse(isChineseLocale(Locale.ENGLISH))
        assertFalse(isChineseLocale(Locale.JAPANESE))
    }
}
