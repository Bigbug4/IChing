package com.bigbug4.iching.audio

import java.util.Locale

/** 设备上已安装的文字转语音引擎候选（packageName 用于 TextToSpeech 构造函数的引擎指定）。 */
internal data class TtsEngineCandidate(val packageName: String, val label: String)

/** 依次尝试的中文区域：优先简体中文，兼容引擎只声明 zh 或繁体/中国香港的情况。 */
internal val CHINESE_LOCALES: List<Locale> = listOf(
    Locale.SIMPLIFIED_CHINESE,
    Locale.CHINESE,
    Locale.TRADITIONAL_CHINESE,
    Locale.forLanguageTag("zh-HK"),
)

internal fun isChineseLocale(locale: Locale): Boolean =
    locale.language.equals("zh", ignoreCase = true)

/**
 * 引擎探测优先级：先试常见带中文声库的通用引擎，再试手机厂商系统引擎。
 * ColorOS/一加等设备的默认引擎常未下载中文声库，直接依赖默认引擎会误判为「不支持中文」。
 */
internal fun orderEngines(candidates: List<TtsEngineCandidate>): List<TtsEngineCandidate> {
    fun score(candidate: TtsEngineCandidate): Int {
        val text = (candidate.label + " " + candidate.packageName).lowercase(Locale.ROOT)
        return when {
            listOf("google", "讯飞", "iflytek", "baidu", "百度", "sogou", "搜狗").any { text.contains(it) } -> 0
            listOf(
                "oppo", "coloros", "oneplus", "一加", "heytap",
                "xiaomi", "miui", "小米", "huawei", "harmony", "samsung", "三星",
            ).any { text.contains(it) } -> 1
            text.contains("chinese") || text.contains("中文") || text.contains("zh") -> 2
            else -> 3
        }
    }
    return candidates.sortedWith(
        compareBy<TtsEngineCandidate> { score(it) }.thenBy { it.packageName },
    )
}
