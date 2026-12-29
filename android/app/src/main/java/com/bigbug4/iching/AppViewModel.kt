package com.bigbug4.iching

import android.app.Application
import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.bigbug4.iching.audio.AudioManager
import com.bigbug4.iching.bridge.BridgeException
import com.bigbug4.iching.bridge.IChingRepository
import com.bigbug4.iching.model.BootstrapInfo
import com.bigbug4.iching.model.ExportFile
import com.bigbug4.iching.model.HistoryItem
import com.bigbug4.iching.model.OptionItem
import com.bigbug4.iching.model.OnlineOutcome
import com.bigbug4.iching.model.ReadingDto
import com.bigbug4.iching.model.SettingsInfo
import com.bigbug4.iching.security.SecretVault
import kotlinx.coroutines.launch

enum class AppTab(val label: String) {
    CAST("推演"),
    HISTORY("历史"),
    FAVORITES("收藏"),
    LEARNING("学习"),
    SETTINGS("设置"),
}

class AppViewModel(application: Application) : AndroidViewModel(application) {

    private val prefs = application.getSharedPreferences("iching_prefs", Context.MODE_PRIVATE)
    val audio = AudioManager(application)

    var booting by mutableStateOf(true)
    var bootError by mutableStateOf<String?>(null)
    var boot by mutableStateOf<BootstrapInfo?>(null)
    var disclaimerAccepted by mutableStateOf(false)

    var tab by mutableStateOf(AppTab.CAST)

    var animationEnabled by mutableStateOf(prefs.getBoolean("animation_enabled", true))

    var casting by mutableStateOf(false)
    var castError by mutableStateOf<String?>(null)

    /** 已算好、等待播放动画的解读；动画只播放它，不重新起卦。 */
    var pendingAnimation by mutableStateOf<ReadingDto?>(null)

    /** 当前展示的结果页解读；非空时覆盖主界面。 */
    var reading by mutableStateOf<ReadingDto?>(null)
    var resultRecordId by mutableStateOf<String?>(null)
    var resultFavorite by mutableStateOf(false)
    var resultFromHistory by mutableStateOf(false)
    var resultBusy by mutableStateOf(false)
    var openingRecord by mutableStateOf(false)

    var history by mutableStateOf<List<HistoryItem>>(emptyList())
    var favorites by mutableStateOf<List<HistoryItem>>(emptyList())
    var historyLoading by mutableStateOf(false)
    var historyError by mutableStateOf<String?>(null)
    var historySearch by mutableStateOf("")

    var message by mutableStateOf<String?>(null)

    // 在线增强（默认关闭；密钥仅加密存于 Android Keystore）
    var hasOnlineKey by mutableStateOf(false)
    var onlineTesting by mutableStateOf(false)
    var onlineTestMessage by mutableStateOf<String?>(null)
    var onlineBusy by mutableStateOf(false)
    var onlineResult by mutableStateOf<OnlineOutcome?>(null)
    var onlineError by mutableStateOf<String?>(null)

    init {
        hasOnlineKey = SecretVault.hasKey(getApplication())
        bootstrap()
    }

    private fun errorText(exc: Throwable): String =
        if (exc is BridgeException) exc.message else (exc.message ?: exc.javaClass.simpleName)

    fun bootstrap() {
        viewModelScope.launch {
            booting = true
            bootError = null
            try {
                val info = IChingRepository.bootstrap(getApplication())
                boot = info
                audio.applySettings(info.settings)
                disclaimerAccepted = info.settings.disclaimerAccepted
                refreshHistoryInternal()
            } catch (exc: Throwable) {
                bootError = errorText(exc)
            } finally {
                booting = false
            }
        }
    }

    fun acceptDisclaimer() {
        viewModelScope.launch {
            try {
                val settings = IChingRepository.acceptDisclaimer(getApplication())
                disclaimerAccepted = true
                boot = boot?.copy(settings = settings)
            } catch (exc: Throwable) {
                message = "保存免责确认失败：${errorText(exc)}"
            }
        }
    }

    fun consumeMessage() {
        message = null
    }

    fun selectTab(next: AppTab) {
        audio.stopAll()
        tab = next
        if (next == AppTab.HISTORY || next == AppTab.FAVORITES) refreshHistory()
    }

    fun refreshHistory() {
        viewModelScope.launch { refreshHistoryInternal() }
    }

    private suspend fun refreshHistoryInternal() {
        historyLoading = true
        historyError = null
        try {
            val app = getApplication<Application>()
            history = IChingRepository.listHistory(app, favoriteOnly = false, search = historySearch)
            favorites = IChingRepository.listHistory(app, favoriteOnly = true)
        } catch (exc: Throwable) {
            historyError = errorText(exc)
        } finally {
            historyLoading = false
        }
    }

    fun updateHistorySearch(text: String) {
        historySearch = text
        refreshHistory()
    }

    fun cast(question: String, category: String, method: String, rule: String, seedText: String) {
        if (casting) return
        castError = null
        if (question.length > 200) {
            castError = "关注问题不超过 200 字"
            return
        }
        if (seedText.isNotBlank() && seedText.any { !it.isDigit() }) {
            castError = "复现 seed 必须为非负整数，留空即使用系统随机源"
            return
        }
        viewModelScope.launch {
            casting = true
            try {
                val result = IChingRepository.cast(
                    getApplication(),
                    question = question,
                    category = category,
                    method = method,
                    ruleProfileId = rule,
                    seedText = seedText,
                )
                castError = null
                if (animationEnabled) {
                    pendingAnimation = result
                } else {
                    showResult(result, recordId = null, favorite = false, fromHistory = false)
                }
            } catch (exc: Throwable) {
                castError = errorText(exc)
            } finally {
                casting = false
            }
        }
    }

    /** 动画终帧确认或跳过：进入结果页。 */
    fun finishAnimation() {
        val result = pendingAnimation ?: return
        pendingAnimation = null
        showResult(result, recordId = null, favorite = false, fromHistory = false)
    }

    private fun showResult(result: ReadingDto, recordId: String?, favorite: Boolean, fromHistory: Boolean) {
        reading = result
        resultRecordId = recordId
        resultFavorite = favorite
        resultFromHistory = fromHistory
        resultBusy = false
        onlineResult = null
        onlineError = null
    }

    fun closeResult() {
        audio.stopAll()
        reading = null
        resultRecordId = null
        resultFavorite = false
        resultFromHistory = false
        resultBusy = false
        onlineResult = null
        onlineError = null
    }

    fun saveCurrent() {
        val current = reading ?: return
        if (resultRecordId != null || resultBusy) return
        viewModelScope.launch {
            resultBusy = true
            try {
                val id = IChingRepository.saveHistory(getApplication(), current)
                resultRecordId = id
                message = "已保存到历史记录"
                refreshHistoryInternal()
            } catch (exc: Throwable) {
                message = "保存失败：${errorText(exc)}"
            } finally {
                resultBusy = false
            }
        }
    }

    fun toggleFavorite() {
        val current = reading ?: return
        if (resultBusy) return
        viewModelScope.launch {
            resultBusy = true
            try {
                val app = getApplication<Application>()
                val id = resultRecordId ?: IChingRepository.saveHistory(app, current).also {
                    resultRecordId = it
                }
                resultFavorite = IChingRepository.setFavorite(app, id, !resultFavorite)
                message = if (resultFavorite) "已加入收藏" else "已取消收藏"
                refreshHistoryInternal()
            } catch (exc: Throwable) {
                message = "收藏操作失败：${errorText(exc)}"
            } finally {
                resultBusy = false
            }
        }
    }

    fun openHistory(recordId: String) {
        if (openingRecord) return
        viewModelScope.launch {
            openingRecord = true
            try {
                val app = getApplication<Application>()
                val loaded = IChingRepository.getHistory(app, recordId)
                val favorite = favorites.any { it.id == recordId } || history.any { it.id == recordId && it.favorite }
                showResult(loaded, recordId = recordId, favorite = favorite, fromHistory = true)
            } catch (exc: Throwable) {
                message = "读取历史失败：${errorText(exc)}"
            } finally {
                openingRecord = false
            }
        }
    }

    fun toggleFavoriteFor(item: HistoryItem) {
        viewModelScope.launch {
            try {
                IChingRepository.setFavorite(getApplication(), item.id, !item.favorite)
                refreshHistoryInternal()
            } catch (exc: Throwable) {
                message = "收藏操作失败：${errorText(exc)}"
            }
        }
    }

    fun deleteRecord(recordId: String) {
        viewModelScope.launch {
            try {
                IChingRepository.deleteHistory(getApplication(), recordId)
                if (resultRecordId == recordId) closeResult()
                message = "已删除该记录"
                refreshHistoryInternal()
            } catch (exc: Throwable) {
                message = "删除失败：${errorText(exc)}"
            }
        }
    }

    fun clearHistory() {
        viewModelScope.launch {
            try {
                val count = IChingRepository.clearHistory(getApplication())
                message = "已清空 $count 条历史记录"
                refreshHistoryInternal()
            } catch (exc: Throwable) {
                message = "清空失败：${errorText(exc)}"
            }
        }
    }

    fun updateAnimationEnabled(enabled: Boolean) {
        animationEnabled = enabled
        prefs.edit().putBoolean("animation_enabled", enabled).apply()
    }

    fun updateDefaults(method: String? = null, rule: String? = null, category: String? = null) {
        viewModelScope.launch {
            try {
                val updated: SettingsInfo = IChingRepository.updateSettings(
                    getApplication(),
                    defaultMethod = method,
                    defaultRule = rule,
                    defaultCategory = category,
                )
                boot = boot?.copy(settings = updated)
                message = "默认设置已保存"
            } catch (exc: Throwable) {
                message = "保存设置失败：${errorText(exc)}"
            }
        }
    }

    fun renderExport(fmt: String, onReady: (ExportFile) -> Unit, onError: (String) -> Unit) {
        val current = reading ?: return
        viewModelScope.launch {
            try {
                onReady(IChingRepository.renderExport(getApplication(), current, fmt))
            } catch (exc: Throwable) {
                onError(errorText(exc))
            }
        }
    }

    fun optionLabel(options: List<OptionItem>, id: String): String =
        options.firstOrNull { it.id == id }?.label ?: id

    // --------------------------------------------------------------------- //
    // 在线增强配置与调用（可选；失败不影响离线结果）
    // --------------------------------------------------------------------- //

    fun saveOnlineConfig(endpoint: String, model: String, secret: String) {
        val ep = endpoint.trim()
        val md = model.trim()
        if (ep.isEmpty()) {
            message = "请填写服务端点"
            return
        }
        if (!ep.startsWith("https://") && !ep.startsWith("http://127.0.0.1") && !ep.startsWith("http://localhost")) {
            message = "服务端点必须为 https://（本机测试可用 http://127.0.0.1 或 http://localhost）"
            return
        }
        if (md.isEmpty()) {
            message = "请填写模型名称"
            return
        }
        if (secret.isNotBlank() && !SecretVault.save(getApplication(), secret)) {
            message = "保存密钥失败：系统密钥库不可用"
            return
        }
        hasOnlineKey = SecretVault.hasKey(getApplication())
        viewModelScope.launch {
            try {
                val updated = IChingRepository.updateSettings(
                    getApplication(),
                    onlineEndpoint = ep,
                    onlineModel = md,
                )
                boot = boot?.copy(settings = updated)
                message = if (secret.isNotBlank()) "在线配置与密钥已保存" else "在线配置已保存"
            } catch (exc: Throwable) {
                message = "保存在线配置失败：${errorText(exc)}"
            }
        }
    }

    fun setOnlineEnabled(enabled: Boolean) {
        val settings = boot?.settings
        if (enabled) {
            if (settings == null || settings.onlineEndpoint.isBlank() || settings.onlineModel.isBlank()) {
                message = "请先填写并保存在线端点与模型"
                return
            }
            if (!SecretVault.hasKey(getApplication())) {
                message = "请先保存 API 密钥，再启用在线增强"
                return
            }
        }
        viewModelScope.launch {
            try {
                val updated = IChingRepository.updateSettings(getApplication(), onlineEnabled = enabled)
                boot = boot?.copy(settings = updated)
                message = if (enabled) "已启用在线增强（仅结果页手动触发）" else "已关闭在线增强，保持完全离线"
            } catch (exc: Throwable) {
                message = "更新在线开关失败：${errorText(exc)}"
            }
        }
    }

    fun clearOnlineKey() {
        SecretVault.clear(getApplication())
        hasOnlineKey = false
        onlineTestMessage = null
        onlineResult = null
        viewModelScope.launch {
            try {
                val updated = IChingRepository.updateSettings(getApplication(), onlineEnabled = false)
                boot = boot?.copy(settings = updated)
                message = "已清除在线密钥并关闭在线增强"
            } catch (exc: Throwable) {
                message = "已清除在线密钥"
            }
        }
    }

    fun testOnline(endpoint: String, model: String) {
        if (onlineTesting) return
        val secret = SecretVault.load(getApplication())
        if (secret.isNullOrBlank()) {
            onlineTestMessage = "尚未保存 API 密钥，请先填写密钥并保存配置"
            return
        }
        val settings = boot?.settings
        val ep = endpoint.trim().ifEmpty { settings?.onlineEndpoint.orEmpty() }
        val md = model.trim().ifEmpty { settings?.onlineModel.orEmpty() }
        viewModelScope.launch {
            onlineTesting = true
            onlineTestMessage = "正在测试连接…"
            try {
                val outcome = IChingRepository.onlineTest(
                    getApplication(),
                    ep,
                    md,
                    secret,
                    settings?.onlineTotalTimeout ?: 20.0,
                )
                onlineTestMessage = if (outcome.ok) {
                    "连接成功：模型 ${outcome.model} 已响应（${outcome.elapsedMs.toInt()} ms）"
                } else {
                    outcome.errorMessage
                }
            } catch (exc: Throwable) {
                onlineTestMessage = "测试连接失败：${errorText(exc)}"
            } finally {
                onlineTesting = false
            }
        }
    }

    fun enhanceOnline() {
        val current = reading ?: return
        if (onlineBusy) return
        val settings = boot?.settings
        if (settings == null || !settings.onlineEnabled) {
            message = "在线增强未开启，请先在设置中配置"
            return
        }
        val secret = SecretVault.load(getApplication())
        if (secret.isNullOrBlank()) {
            message = "尚未保存 API 密钥"
            return
        }
        viewModelScope.launch {
            onlineBusy = true
            onlineError = null
            try {
                onlineResult = IChingRepository.onlineEnhance(
                    getApplication(),
                    current,
                    settings.onlineEndpoint,
                    settings.onlineModel,
                    secret,
                    settings.onlineTotalTimeout,
                )
            } catch (exc: Throwable) {
                onlineError = errorText(exc)
            } finally {
                onlineBusy = false
            }
        }
    }

    fun clearOnlineResult() {
        onlineResult = null
        onlineError = null
    }

    // --------------------------------------------------------------------- //
    // 音频与朗读（朗读只由用户点击触发；与页面生命周期绑定）
    // --------------------------------------------------------------------- //

    fun toggleReadingSpeech() {
        if (audio.speaking) {
            audio.stopSpeech()
            return
        }
        val current = reading ?: return
        viewModelScope.launch {
            try {
                val script = IChingRepository.speechReading(getApplication(), current.raw)
                if (!audio.speak(script)) {
                    message = audio.lastError ?: "当前设备无法朗读"
                }
            } catch (exc: Throwable) {
                message = "朗读准备失败：${errorText(exc)}"
            }
        }
    }

    fun stopSpeech() {
        audio.stopSpeech()
    }

    fun updateAudioSettings(soundEnabled: Boolean, sfxVolume: Double, speechRate: Double) {
        viewModelScope.launch {
            try {
                val updated = IChingRepository.updateSettings(
                    getApplication(),
                    soundEnabled = soundEnabled,
                    sfxVolume = sfxVolume,
                    speechRate = speechRate,
                )
                boot = boot?.copy(settings = updated)
                audio.applySettings(updated)
                message = "音频设置已保存"
            } catch (exc: Throwable) {
                message = "保存音频设置失败：${errorText(exc)}"
            }
        }
    }

    fun previewSpeech() {
        viewModelScope.launch {
            try {
                val script = IChingRepository.speechPreview(getApplication())
                if (!audio.speak(script)) {
                    message = audio.lastError ?: "当前设备无法朗读"
                }
            } catch (exc: Throwable) {
                message = "试听失败：${errorText(exc)}"
            }
        }
    }

    override fun onCleared() {
        audio.shutdown()
        super.onCleared()
    }
}
