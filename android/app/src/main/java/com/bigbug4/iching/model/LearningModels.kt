package com.bigbug4.iching.model

import org.json.JSONObject

/** 学习模块 DTO（与桌面端 LearningService 输出一致，独立于占卜解读模型）。 */

data class LearningBrief(
    val key: String,
    val number: Int,
    val name: String,
    val shortName: String,
    val upper: String,
    val lower: String,
    val keywords: List<String>,
    val bookmarked: Boolean = false,
    val read: Boolean = false,
)

data class LearningHexagram(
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
    val source: Map<String, String>,
)

data class LearningNote(
    val id: Long,
    val text: String,
    val updatedAt: String,
)

data class LearningDetail(
    val hexagram: LearningHexagram,
    val transforms: Map<String, LearningBrief>,
    val bookmarked: Boolean,
    val isRead: Boolean,
    val readCount: Int,
    val notes: List<LearningNote>,
    val disclaimer: String,
)

data class BasicSection(val title: String, val paragraphs: List<String>)

data class LearningBasics(val disclaimer: String, val sections: List<BasicSection>)

data class LearningSearchResult(val items: List<LearningBrief>, val total: Int)

data class LearningRelationStats(
    val total: Int,
    val cuoPairs: Int,
    val zongPairs: Int,
    val selfZong: List<LearningBrief>,
)

data class LearningRelations(
    val current: LearningBrief?,
    val cuo: LearningBrief?,
    val zong: LearningBrief?,
    val hu: LearningBrief?,
    val stats: LearningRelationStats,
) {
    fun target(role: String): LearningBrief? = when (role) {
        "cuo" -> cuo
        "zong" -> zong
        "hu" -> hu
        else -> null
    }
}

data class LearningStats(
    val totalAttempts: Int = 0,
    val correctAttempts: Int = 0,
    val uniqueQuestions: Int = 0,
    val wrongCount: Int = 0,
    val readHexagrams: Int = 0,
    val bookmarks: Int = 0,
    val notes: Int = 0,
)

data class QuizQuestion(
    val id: String,
    val kind: String,
    val kindLabel: String,
    val prompt: String,
    val options: List<String>,
    val hexKey: String?,
)

data class QuizKind(val id: String, val label: String)

data class QuizBatch(val questions: List<QuizQuestion>, val kinds: List<QuizKind>)

data class AnswerResult(
    val correct: Boolean,
    val answer: String,
    val explanation: String,
    val stats: LearningStats,
)

// --------------------------------------------------------------------------- //
// JSON 解析
// --------------------------------------------------------------------------- //

private fun JSONObject.s(key: String, fallback: String = ""): String =
    if (isNull(key)) fallback else optString(key, fallback)

private fun JSONObject.sOrNull(key: String): String? =
    if (isNull(key)) null else optString(key, "").ifEmpty { null }

private fun JSONObject.strList(key: String): List<String> {
    val arr = optJSONArray(key) ?: return emptyList()
    return buildList { for (i in 0 until arr.length()) add(arr.optString(i)) }
}

private fun JSONObject.strMap(key: String): Map<String, String> {
    val obj = optJSONObject(key) ?: return emptyMap()
    val out = linkedMapOf<String, String>()
    for (k in obj.keys()) out[k] = obj.s(k)
    return out
}

fun parseLearningBrief(json: JSONObject?): LearningBrief? {
    if (json == null) return null
    return LearningBrief(
        key = json.s("key"),
        number = json.optInt("number", 0),
        name = json.s("name"),
        shortName = json.s("short_name"),
        upper = json.s("upper"),
        lower = json.s("lower"),
        keywords = json.strList("keywords"),
        bookmarked = json.optBoolean("bookmarked", false),
        read = json.optBoolean("read", false),
    )
}

fun parseLearningHexagram(json: JSONObject): LearningHexagram = LearningHexagram(
    number = json.optInt("number", 0),
    key = json.s("key"),
    name = json.s("name"),
    shortName = json.s("short_name"),
    upper = json.s("upper"),
    lower = json.s("lower"),
    judgment = json.s("judgment"),
    lines = json.strList("lines"),
    use = json.sOrNull("use"),
    translation = json.s("translation"),
    xiang = json.sOrNull("xiang"),
    keywords = json.strList("keywords"),
    insight = json.s("insight"),
    source = json.strMap("source"),
)

fun parseLearningNote(json: JSONObject): LearningNote = LearningNote(
    id = json.optLong("id", 0L),
    text = json.s("text"),
    updatedAt = json.s("updated_at"),
)

fun parseLearningBasics(json: JSONObject): LearningBasics {
    val arr = json.optJSONArray("sections") ?: return LearningBasics(json.s("disclaimer"), emptyList())
    val sections = buildList {
        for (i in 0 until arr.length()) {
            val obj = arr.optJSONObject(i) ?: continue
            add(BasicSection(obj.s("title"), obj.strList("paragraphs")))
        }
    }
    return LearningBasics(json.s("disclaimer"), sections)
}

fun parseLearningDetail(json: JSONObject): LearningDetail {
    val transforms = linkedMapOf<String, LearningBrief>()
    json.optJSONObject("transforms")?.let { obj ->
        for (k in obj.keys()) parseLearningBrief(obj.optJSONObject(k))?.let { transforms[k] = it }
    }
    val notesArr = json.optJSONArray("notes")
    val notes = buildList {
        if (notesArr != null) {
            for (i in 0 until notesArr.length()) {
                notesArr.optJSONObject(i)?.let { add(parseLearningNote(it)) }
            }
        }
    }
    return LearningDetail(
        hexagram = parseLearningHexagram(json.optJSONObject("hexagram") ?: JSONObject()),
        transforms = transforms,
        bookmarked = json.optBoolean("bookmarked", false),
        isRead = json.optBoolean("is_read", false),
        readCount = json.optInt("read_count", 0),
        notes = notes,
        disclaimer = json.s("disclaimer"),
    )
}

fun parseLearningSearch(json: JSONObject): LearningSearchResult {
    val arr = json.optJSONArray("items")
    val items = buildList {
        if (arr != null) {
            for (i in 0 until arr.length()) parseLearningBrief(arr.optJSONObject(i))?.let { add(it) }
        }
    }
    return LearningSearchResult(items, json.optInt("total", 64))
}

fun parseLearningStats(json: JSONObject): LearningStats = LearningStats(
    totalAttempts = json.optInt("total_attempts", 0),
    correctAttempts = json.optInt("correct_attempts", 0),
    uniqueQuestions = json.optInt("unique_questions", 0),
    wrongCount = json.optInt("wrong_count", 0),
    readHexagrams = json.optInt("read_hexagrams", 0),
    bookmarks = json.optInt("bookmarks", 0),
    notes = json.optInt("notes", 0),
)

fun parseLearningRelations(json: JSONObject): LearningRelations {
    val statsJson = json.optJSONObject("stats") ?: JSONObject()
    val selfArr = statsJson.optJSONArray("self_zong")
    val selfZong = buildList {
        if (selfArr != null) {
            for (i in 0 until selfArr.length()) parseLearningBrief(selfArr.optJSONObject(i))?.let { add(it) }
        }
    }
    val rel = json.optJSONObject("relations")
    return LearningRelations(
        current = parseLearningBrief(json.optJSONObject("current")),
        cuo = parseLearningBrief(rel?.optJSONObject("cuo")),
        zong = parseLearningBrief(rel?.optJSONObject("zong")),
        hu = parseLearningBrief(rel?.optJSONObject("hu")),
        stats = LearningRelationStats(
            total = statsJson.optInt("total", 64),
            cuoPairs = statsJson.optInt("cuo_pairs", 0),
            zongPairs = statsJson.optInt("zong_pairs", 0),
            selfZong = selfZong,
        ),
    )
}

fun parseQuizQuestion(json: JSONObject): QuizQuestion = QuizQuestion(
    id = json.s("id"),
    kind = json.s("kind"),
    kindLabel = json.s("kind_label"),
    prompt = json.s("prompt"),
    options = json.strList("options"),
    hexKey = json.sOrNull("hex_key"),
)

fun parseQuizBatch(json: JSONObject): QuizBatch {
    val qArr = json.optJSONArray("questions")
    val questions = buildList {
        if (qArr != null) {
            for (i in 0 until qArr.length()) qArr.optJSONObject(i)?.let { add(parseQuizQuestion(it)) }
        }
    }
    val kindsArr = json.optJSONArray("answering_kinds")
    val kinds = buildList {
        if (kindsArr != null) {
            for (i in 0 until kindsArr.length()) {
                val obj = kindsArr.optJSONObject(i) ?: continue
                add(QuizKind(obj.s("id"), obj.s("label")))
            }
        }
    }
    return QuizBatch(questions, kinds)
}

fun parseLearningAnswer(json: JSONObject): AnswerResult = AnswerResult(
    correct = json.optBoolean("correct", false),
    answer = json.s("answer"),
    explanation = json.s("explanation"),
    stats = parseLearningStats(json.optJSONObject("stats") ?: JSONObject()),
)
