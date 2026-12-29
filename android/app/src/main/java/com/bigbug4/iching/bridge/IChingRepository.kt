package com.bigbug4.iching.bridge

import android.content.Context
import com.bigbug4.iching.model.BootstrapInfo
import com.bigbug4.iching.model.parseBootstrap
import com.bigbug4.iching.model.parseReading
import com.bigbug4.iching.model.parseSettings
import com.bigbug4.iching.model.AnswerResult
import com.bigbug4.iching.model.ExportFile
import com.bigbug4.iching.model.HistoryItem
import com.bigbug4.iching.model.LearningBasics
import com.bigbug4.iching.model.LearningBrief
import com.bigbug4.iching.model.LearningDetail
import com.bigbug4.iching.model.LearningNote
import com.bigbug4.iching.model.LearningRelations
import com.bigbug4.iching.model.LearningSearchResult
import com.bigbug4.iching.model.LearningStats
import com.bigbug4.iching.model.OnlineOutcome
import com.bigbug4.iching.model.QuizBatch
import com.bigbug4.iching.model.QuizKind
import com.bigbug4.iching.model.QuizQuestion
import com.bigbug4.iching.model.ReadingDto
import com.bigbug4.iching.model.SettingsInfo
import com.bigbug4.iching.model.SpeechScript
import com.bigbug4.iching.model.parseSpeechScript
import com.bigbug4.iching.model.parseExport
import com.bigbug4.iching.model.parseHistoryList
import com.bigbug4.iching.model.parseLearningAnswer
import com.bigbug4.iching.model.parseLearningBasics
import com.bigbug4.iching.model.parseLearningBrief
import com.bigbug4.iching.model.parseLearningDetail
import com.bigbug4.iching.model.parseLearningNote
import com.bigbug4.iching.model.parseLearningRelations
import com.bigbug4.iching.model.parseLearningSearch
import com.bigbug4.iching.model.parseLearningStats
import com.bigbug4.iching.model.parseOnlineOutcome
import com.bigbug4.iching.model.parseQuizBatch
import com.bigbug4.iching.model.parseQuizQuestion
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

class BridgeException(val code: String, override val message: String) : Exception(message)

/** 面向业务层的高层封装：统一在 IO 线程调用 PythonBridge 并解析 DTO。 */
object IChingRepository {

    private suspend fun rawCall(
        context: Context,
        method: String,
        payload: JSONObject? = null,
        timeoutSeconds: Long = 60,
    ): JSONObject {
        val response = withContext(Dispatchers.IO) {
            PythonBridge.call(context.applicationContext, method, payload, timeoutSeconds)
        }
        if (!response.ok || response.data == null) {
            throw BridgeException(response.code ?: "unknown_error", response.message ?: "未知错误")
        }
        return response.data
    }

    private fun dataDirs(context: Context): Pair<File, File> =
        File(context.filesDir, "iching") to File(context.filesDir, "config")

    suspend fun bootstrap(context: Context): BootstrapInfo {
        val (dataDir, configDir) = dataDirs(context)
        val payload = JSONObject()
            .put("data_dir", dataDir.absolutePath)
            .put("config_dir", configDir.absolutePath)
        return parseBootstrap(rawCall(context, "bootstrap", payload, timeoutSeconds = 90))
    }

    suspend fun cast(
        context: Context,
        question: String,
        category: String,
        method: String,
        ruleProfileId: String,
        seedText: String,
    ): ReadingDto {
        val payload = JSONObject()
            .put("question", question)
            .put("category", category)
            .put("method", method)
            .put("rule_profile_id", ruleProfileId)
            .put("seed_text", seedText)
        val data = rawCall(context, "cast", payload)
        val snapshot = data.optJSONObject("reading")
            ?: throw BridgeException("invalid_response", "桥接返回缺少 reading")
        return parseReading(snapshot)
    }

    suspend fun saveHistory(context: Context, reading: ReadingDto): String {
        val payload = JSONObject().put("reading", reading.raw)
        return rawCall(context, "history_save", payload).optString("id")
    }

    suspend fun listHistory(
        context: Context,
        favoriteOnly: Boolean,
        search: String = "",
    ): List<HistoryItem> {
        val payload = JSONObject()
            .put("favorite_only", favoriteOnly)
            .put("limit", 500)
        if (search.isNotBlank()) payload.put("search", search.trim())
        return parseHistoryList(rawCall(context, "history_list", payload))
    }

    suspend fun getHistory(context: Context, recordId: String): ReadingDto {
        val payload = JSONObject().put("id", recordId)
        val data = rawCall(context, "history_get", payload)
        val snapshot = data.optJSONObject("reading")
            ?: throw BridgeException("invalid_response", "桥接返回缺少 reading")
        return parseReading(snapshot)
    }

    suspend fun setFavorite(context: Context, recordId: String, favorite: Boolean?): Boolean {
        val payload = JSONObject().put("id", recordId)
        if (favorite != null) payload.put("favorite", favorite)
        return rawCall(context, "history_favorite", payload).optBoolean("favorite", false)
    }

    suspend fun deleteHistory(context: Context, recordId: String): Boolean {
        val payload = JSONObject().put("id", recordId)
        return rawCall(context, "history_delete", payload).optBoolean("deleted", false)
    }

    suspend fun clearHistory(context: Context): Int {
        return rawCall(context, "history_clear").optInt("deleted", 0)
    }

    suspend fun renderExport(context: Context, reading: ReadingDto, fmt: String): ExportFile {
        val payload = JSONObject()
            .put("reading", reading.raw)
            .put("fmt", fmt)
        return parseExport(rawCall(context, "render_export", payload))
    }

    suspend fun updateSettings(
        context: Context,
        defaultMethod: String? = null,
        defaultRule: String? = null,
        defaultCategory: String? = null,
        onlineEnabled: Boolean? = null,
        onlineEndpoint: String? = null,
        onlineModel: String? = null,
        onlineTotalTimeout: Double? = null,
        soundEnabled: Boolean? = null,
        sfxVolume: Double? = null,
        speechRate: Double? = null,
    ): SettingsInfo {
        val payload = JSONObject()
        defaultMethod?.let { payload.put("default_method", it) }
        defaultRule?.let { payload.put("default_rule", it) }
        defaultCategory?.let { payload.put("default_category", it) }
        onlineEnabled?.let { payload.put("online_enabled", it) }
        onlineEndpoint?.let { payload.put("online_endpoint", it) }
        onlineModel?.let { payload.put("online_model", it) }
        onlineTotalTimeout?.let { payload.put("online_total_timeout", it) }
        soundEnabled?.let { payload.put("sound_enabled", it) }
        sfxVolume?.let { payload.put("sfx_volume", it) }
        speechRate?.let { payload.put("speech_rate", it) }
        return parseSettings(rawCall(context, "settings_set", payload))
    }

    // --------------------------------------------------------------------- //
    // 音频朗读稿（只读文本；播放由 AudioManager 负责）
    // --------------------------------------------------------------------- //

    suspend fun speechReading(
        context: Context,
        reading: JSONObject,
        category: String? = null,
    ): SpeechScript {
        val payload = JSONObject().put("reading", reading)
        category?.let { payload.put("category", it) }
        return parseSpeechScript(rawCall(context, "speech_reading", payload))
    }

    suspend fun speechLearningDetail(context: Context, key: String): SpeechScript =
        parseSpeechScript(rawCall(context, "speech_learning_detail", JSONObject().put("key", key)))

    suspend fun speechBasics(context: Context): SpeechScript =
        parseSpeechScript(rawCall(context, "speech_basics"))

    suspend fun speechPreview(context: Context): SpeechScript =
        parseSpeechScript(rawCall(context, "speech_preview"))

    suspend fun acceptDisclaimer(context: Context): SettingsInfo {
        return parseSettings(rawCall(context, "accept_disclaimer"))
    }

    // --------------------------------------------------------------------- //
    // 学习模块（与占卜正交：不写历史，不调用起卦/规则）
    // --------------------------------------------------------------------- //

    suspend fun learningBasics(context: Context): LearningBasics {
        return parseLearningBasics(rawCall(context, "learning_basics"))
    }

    suspend fun learningSearch(
        context: Context,
        query: String = "",
        field: String = "all",
    ): LearningSearchResult {
        val payload = JSONObject().put("query", query).put("field", field)
        return parseLearningSearch(rawCall(context, "learning_search", payload))
    }

    suspend fun learningDetail(
        context: Context,
        hexKey: String,
        markRead: Boolean = true,
    ): LearningDetail {
        val payload = JSONObject().put("hex_key", hexKey).put("mark_read", markRead)
        return parseLearningDetail(rawCall(context, "learning_detail", payload))
    }

    suspend fun learningBookmark(
        context: Context,
        hexKey: String,
        enabled: Boolean? = null,
    ): Boolean {
        val payload = JSONObject().put("hex_key", hexKey)
        if (enabled != null) payload.put("enabled", enabled)
        return rawCall(context, "learning_bookmark", payload).optBoolean("bookmarked", false)
    }

    suspend fun learningNoteAdd(context: Context, hexKey: String, text: String): LearningNote {
        val payload = JSONObject().put("hex_key", hexKey).put("text", text)
        return parseLearningNote(rawCall(context, "learning_note_add", payload).optJSONObject("note") ?: JSONObject())
    }

    suspend fun learningNoteDelete(context: Context, noteId: Long): Boolean {
        val payload = JSONObject().put("note_id", noteId)
        return rawCall(context, "learning_note_delete", payload).optBoolean("deleted", false)
    }

    suspend fun learningRelations(context: Context, hexKey: String?): LearningRelations {
        val payload = JSONObject()
        if (!hexKey.isNullOrBlank()) payload.put("hex_key", hexKey)
        return parseLearningRelations(rawCall(context, "learning_relations", payload))
    }

    suspend fun learningQuiz(context: Context, kinds: List<String>, limit: Int): QuizBatch {
        val payload = JSONObject().put("limit", limit)
        if (kinds.isNotEmpty()) payload.put("kinds", JSONArray(kinds))
        return parseQuizBatch(rawCall(context, "learning_quiz", payload))
    }

    suspend fun learningQuizKinds(context: Context): List<QuizKind> {
        val arr = rawCall(context, "learning_quiz_kinds").optJSONArray("kinds") ?: JSONArray()
        return buildList {
            for (i in 0 until arr.length()) {
                val obj = arr.optJSONObject(i) ?: continue
                add(QuizKind(obj.optString("id"), obj.optString("label")))
            }
        }
    }

    suspend fun learningAnswer(context: Context, questionId: String, chosen: String): AnswerResult {
        val payload = JSONObject().put("question_id", questionId).put("chosen", chosen)
        return parseLearningAnswer(rawCall(context, "learning_answer", payload))
    }

    suspend fun learningWrong(context: Context): List<QuizQuestion> {
        val arr = rawCall(context, "learning_wrong").optJSONArray("questions") ?: JSONArray()
        return buildList {
            for (i in 0 until arr.length()) arr.optJSONObject(i)?.let { add(parseQuizQuestion(it)) }
        }
    }

    suspend fun learningStats(context: Context): LearningStats {
        return parseLearningStats(rawCall(context, "learning_stats"))
    }

    suspend fun learningExport(context: Context, fmt: String): ExportFile {
        val payload = JSONObject().put("fmt", fmt)
        return parseExport(rawCall(context, "learning_export", payload))
    }

    suspend fun learningClear(context: Context): Boolean {
        return rawCall(context, "learning_clear").optBoolean("cleared", false)
    }

    // --------------------------------------------------------------------- //
    // 在线增强（可选，默认关闭；密钥仅在内存中经桥接传入本次请求）
    // --------------------------------------------------------------------- //

    suspend fun onlineTest(
        context: Context,
        endpoint: String,
        model: String,
        apiKey: String,
        totalTimeout: Double,
    ): OnlineOutcome {
        val payload = JSONObject()
            .put("enabled", true)
            .put("endpoint", endpoint)
            .put("model", model)
            .put("api_key", apiKey)
            .put("total_timeout", totalTimeout)
        return parseOnlineOutcome(rawCall(context, "online_test", payload, timeoutSeconds = 30))
    }

    suspend fun onlineEnhance(
        context: Context,
        reading: ReadingDto,
        endpoint: String,
        model: String,
        apiKey: String,
        totalTimeout: Double,
    ): OnlineOutcome {
        val payload = JSONObject()
            .put("reading", reading.raw)
            .put("enabled", true)
            .put("endpoint", endpoint)
            .put("model", model)
            .put("api_key", apiKey)
            .put("total_timeout", totalTimeout)
        return parseOnlineOutcome(rawCall(context, "online_enhance", payload, timeoutSeconds = 60))
    }
}
