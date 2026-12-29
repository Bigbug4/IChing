package com.bigbug4.iching.model

import org.json.JSONArray
import org.json.JSONObject

/** 桥接层基础数据模型；字段与桌面端 `reading_to_snapshot` 保持一致。 */

data class OptionItem(val id: String, val label: String)

data class SettingsInfo(
    val disclaimerAccepted: Boolean = false,
    val defaultMethod: String = "coins3",
    val defaultRule: String = "zhuxi",
    val defaultCategory: String = "general",
    val onlineEnabled: Boolean = false,
    val onlineEndpoint: String = "",
    val onlineModel: String = "",
    val onlineTotalTimeout: Double = 20.0,
    val soundEnabled: Boolean = true,
    val sfxVolume: Double = 0.7,
    val speechRate: Double = 1.0,
    val speechVoice: String = "",
)

data class BootstrapInfo(
    val bridgeVersion: String,
    val appVersion: String,
    val contentVersion: String,
    val hexagramCount: Int,
    val disclaimer: String,
    val footer: String,
    val categories: List<OptionItem>,
    val rules: List<OptionItem>,
    val methods: List<OptionItem>,
    val settings: SettingsInfo,
    val historyCount: Int,
)

data class CastingInfo(
    val method: String,
    val lines: List<Int>,
    val seed: Long?,
    val question: String?,
    val category: String,
    val createdAt: String,
) {
    val movingPositions: List<Int>
        get() = lines.mapIndexedNotNull { index, value -> if (value == 6 || value == 9) index + 1 else null }
}

data class HexagramInfo(
    val number: Int,
    val key: String,
    val name: String,
    val shortName: String,
    val upper: String,
    val lower: String,
    val judgment: String,
    val lines: List<String>,
    val use: String?,
    val translation: String,
    val xiang: String?,
    val keywords: List<String>,
    val insight: String,
)

data class FocusTextItem(
    val hexagramRole: String,
    val part: String,
    val lineNo: Int?,
    val text: String,
    val primary: Boolean,
    val label: String,
)

data class TraceItem(
    val step: Int,
    val movingCount: Int,
    val ruleId: String,
    val ruleText: String,
    val citation: String,
    val selections: List<String>,
)

data class AnalysisInfo(
    val templateId: String,
    val title: String,
    val intro: String,
    val perspective: String,
    val keywords: List<String>,
    val insight: String,
    val focusTexts: List<FocusTextItem>,
    val reflectionQuestions: List<String>,
    val actionTips: List<String>,
    val disclaimers: List<String>,
)

data class ReadingDto(
    val raw: JSONObject,
    val casting: CastingInfo,
    val primary: HexagramInfo,
    val changed: HexagramInfo?,
    val transforms: Map<String, HexagramInfo>,
    val focusTexts: List<FocusTextItem>,
    val trace: List<TraceItem>,
    val ruleProfileId: String,
    val ruleProfileVersion: String,
    val contentVersion: String,
    val templateId: String?,
    val templateVersion: String?,
    val analysis: AnalysisInfo?,
) {
    val movingPositions: List<Int> get() = casting.movingPositions
    val cuo: HexagramInfo? get() = transforms["cuo"]
    val zong: HexagramInfo? get() = transforms["zong"]
    val hu: HexagramInfo? get() = transforms["hu"]
}

data class HistoryItem(
    val id: String,
    val createdAt: String,
    val question: String?,
    val category: String,
    val primaryKey: String,
    val primaryName: String,
    val changedName: String,
    val movingCsv: String,
    val favorite: Boolean,
    val favoritedAt: String?,
)

data class ExportFile(
    val filename: String,
    val mime: String,
    val content: String,
)

data class OnlineOutcome(
    val ok: Boolean,
    val text: String,
    val model: String,
    val errorCode: String,
    val errorMessage: String,
    val elapsedMs: Double,
    val notice: String,
)

// --------------------------------------------------------------------------- //
// JSON 解析
// --------------------------------------------------------------------------- //

private fun JSONObject.text(key: String, fallback: String = ""): String =
    if (isNull(key)) fallback else optString(key, fallback)

private fun JSONObject.textOrNull(key: String): String? =
    if (isNull(key)) null else optString(key, "").ifEmpty { null }

private fun JSONObject.stringList(key: String): List<String> {
    val array = optJSONArray(key) ?: return emptyList()
    return buildList {
        for (i in 0 until array.length()) add(array.optString(i))
    }
}

private fun JSONObject.optionList(key: String): List<OptionItem> {
    val array = optJSONArray(key) ?: return emptyList()
    return buildList {
        for (i in 0 until array.length()) {
            val obj = array.optJSONObject(i) ?: continue
            add(OptionItem(obj.text("id"), obj.text("label")))
        }
    }
}

fun parseSettings(json: JSONObject): SettingsInfo = SettingsInfo(
    disclaimerAccepted = json.optBoolean("disclaimer_accepted", false),
    defaultMethod = json.text("default_method", "coins3"),
    defaultRule = json.text("default_rule", "zhuxi"),
    defaultCategory = json.text("default_category", "general"),
    onlineEnabled = json.optBoolean("online_enabled", false),
    onlineEndpoint = json.text("online_endpoint"),
    onlineModel = json.text("online_model"),
    onlineTotalTimeout = json.optDouble("online_total_timeout", 20.0),
    soundEnabled = json.optBoolean("sound_enabled", true),
    sfxVolume = json.optDouble("sfx_volume", 0.7),
    speechRate = json.optDouble("speech_rate", 1.0),
    speechVoice = json.optString("speech_voice", ""),
)

fun parseBootstrap(json: JSONObject): BootstrapInfo = BootstrapInfo(
    bridgeVersion = json.text("bridge_version"),
    appVersion = json.text("app_version"),
    contentVersion = json.text("content_version"),
    hexagramCount = json.optInt("hexagram_count", 0),
    disclaimer = json.text("disclaimer"),
    footer = json.text("footer"),
    categories = json.optionList("categories"),
    rules = json.optionList("rules"),
    methods = json.optionList("methods"),
    settings = json.optJSONObject("settings")?.let { parseSettings(it) } ?: SettingsInfo(),
    historyCount = json.optInt("history_count", 0),
)

fun parseCasting(json: JSONObject): CastingInfo {
    val linesArray: JSONArray = json.optJSONArray("lines") ?: JSONArray()
    return CastingInfo(
        method = json.text("method", "coins3"),
        lines = buildList {
            for (i in 0 until linesArray.length()) add(linesArray.optInt(i))
        },
        seed = if (json.isNull("seed")) null else json.optLong("seed"),
        question = json.textOrNull("question"),
        category = json.text("category", "general"),
        createdAt = json.text("created_at"),
    )
}

fun parseHexagram(json: JSONObject): HexagramInfo = HexagramInfo(
    number = json.optInt("number", 0),
    key = json.text("key"),
    name = json.text("name"),
    shortName = json.text("short_name"),
    upper = json.text("upper"),
    lower = json.text("lower"),
    judgment = json.text("judgment"),
    lines = json.stringList("lines"),
    use = json.textOrNull("use"),
    translation = json.text("translation"),
    xiang = json.textOrNull("xiang"),
    keywords = json.stringList("keywords"),
    insight = json.text("insight"),
)

fun parseFocusText(json: JSONObject): FocusTextItem = FocusTextItem(
    hexagramRole = json.text("hexagram_role"),
    part = json.text("part"),
    lineNo = if (json.isNull("line_no")) null else json.optInt("line_no"),
    text = json.text("text"),
    primary = json.optBoolean("primary", false),
    label = json.text("label"),
)

fun parseTrace(json: JSONObject): TraceItem = TraceItem(
    step = json.optInt("step", 0),
    movingCount = json.optInt("moving_count", 0),
    ruleId = json.text("rule_id"),
    ruleText = json.text("rule_text"),
    citation = json.text("citation"),
    selections = json.stringList("selections"),
)

fun parseAnalysis(json: JSONObject): AnalysisInfo {
    val focusArray = json.optJSONArray("focus_texts") ?: JSONArray()
    val focus = buildList {
        for (i in 0 until focusArray.length()) {
            focusArray.optJSONObject(i)?.let { add(parseFocusText(it)) }
        }
    }
    return AnalysisInfo(
        templateId = json.text("template_id"),
        title = json.text("title"),
        intro = json.text("intro"),
        perspective = json.text("perspective"),
        keywords = json.stringList("keywords"),
        insight = json.text("insight"),
        focusTexts = focus,
        reflectionQuestions = json.stringList("reflection_questions"),
        actionTips = json.stringList("action_tips"),
        disclaimers = json.stringList("disclaimers"),
    )
}

fun parseReading(snapshot: JSONObject): ReadingDto {
    val focusArray = snapshot.optJSONArray("focus_texts") ?: JSONArray()
    val focus = buildList {
        for (i in 0 until focusArray.length()) {
            focusArray.optJSONObject(i)?.let { add(parseFocusText(it)) }
        }
    }
    val traceArray = snapshot.optJSONArray("trace") ?: JSONArray()
    val trace = buildList {
        for (i in 0 until traceArray.length()) {
            traceArray.optJSONObject(i)?.let { add(parseTrace(it)) }
        }
    }
    val transforms = linkedMapOf<String, HexagramInfo>()
    snapshot.optJSONObject("transforms")?.let { obj ->
        for (key in obj.keys()) {
            obj.optJSONObject(key)?.let { transforms[key] = parseHexagram(it) }
        }
    }
    return ReadingDto(
        raw = snapshot,
        casting = parseCasting(snapshot.optJSONObject("casting") ?: JSONObject()),
        primary = parseHexagram(snapshot.optJSONObject("primary") ?: JSONObject()),
        changed = snapshot.optJSONObject("changed")?.let { parseHexagram(it) },
        transforms = transforms,
        focusTexts = focus,
        trace = trace,
        ruleProfileId = snapshot.text("rule_profile_id"),
        ruleProfileVersion = snapshot.text("rule_profile_version"),
        contentVersion = snapshot.text("content_version"),
        templateId = snapshot.textOrNull("template_id"),
        templateVersion = snapshot.textOrNull("template_version"),
        analysis = snapshot.optJSONObject("analysis")?.let { parseAnalysis(it) },
    )
}

fun parseHistoryItem(json: JSONObject): HistoryItem = HistoryItem(
    id = json.text("id"),
    createdAt = json.text("created_at"),
    question = json.textOrNull("question"),
    category = json.text("category", "general"),
    primaryKey = json.text("primary_key"),
    primaryName = json.text("primary_name"),
    changedName = json.text("changed_name"),
    movingCsv = json.text("moving_csv"),
    favorite = json.optBoolean("favorite", false),
    favoritedAt = json.textOrNull("favorited_at"),
)

fun parseHistoryList(json: JSONObject): List<HistoryItem> {
    val array = json.optJSONArray("items") ?: return emptyList()
    return buildList {
        for (i in 0 until array.length()) {
            array.optJSONObject(i)?.let { add(parseHistoryItem(it)) }
        }
    }
}

fun parseExport(json: JSONObject): ExportFile = ExportFile(
    filename = json.text("filename"),
    mime = json.text("mime"),
    content = json.text("content"),
)

fun parseOnlineOutcome(json: JSONObject): OnlineOutcome = OnlineOutcome(
    ok = json.optBoolean("ok", false),
    text = json.text("text"),
    model = json.text("model"),
    errorCode = json.text("error_code"),
    errorMessage = json.text("error_message"),
    elapsedMs = json.optDouble("elapsed_ms", 0.0),
    notice = json.text("notice"),
)
