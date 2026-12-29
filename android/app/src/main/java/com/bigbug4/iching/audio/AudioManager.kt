package com.bigbug4.iching.audio

import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager as SystemAudioManager
import android.media.SoundPool
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.bigbug4.iching.model.SettingsInfo
import com.bigbug4.iching.model.SpeechScript
import java.util.Locale

enum class TtsStatus { INITIALIZING, READY, MISSING_LANGUAGE, UNAVAILABLE }

/** 与桌面端 casting_animation.py / audio_manager.py 完全一致的时间轴与事件表。 */
internal const val INTRO_MS = 780
internal const val TOSS_MS = 1450
internal const val FLIP_MS = 780
internal const val TOTAL_TOSS_MS = 6 * TOSS_MS

internal val SOUND_NAMES = listOf("intro", "coin_a", "coin_b", "line_static", "line_moving", "complete")

internal data class SoundEvent(val offsetMs: Int, val name: String)

internal fun soundEvents(lineValues: List<Int>): List<SoundEvent> {
    val events = mutableListOf<SoundEvent>(SoundEvent(0, "intro"))
    for (i in 0 until 6) {
        events += SoundEvent(INTRO_MS + i * TOSS_MS + 120, if (i % 2 == 0) "coin_a" else "coin_b")
        val moving = i < lineValues.size && (lineValues[i] == 6 || lineValues[i] == 9)
        events += SoundEvent(INTRO_MS + i * TOSS_MS + FLIP_MS, if (moving) "line_moving" else "line_static")
    }
    events += SoundEvent(INTRO_MS + TOTAL_TOSS_MS, "complete")
    return events
}

/**
 * Android 音频管理器：SoundPool 短音效 + 系统 TextToSpeech 朗读。
 * - 不新增权限；音效资源来自 app/src/main/assets/audio/（与桌面同源）。
 * - 中文语音包依赖系统引擎；缺失时降级为明确提示，不影响离线主流程。
 */
class AudioManager(context: Context) {

    var soundEnabled by mutableStateOf(true)
    var sfxVolume by mutableStateOf(0.7f)
    var speechRate by mutableStateOf(1.0f)
    var ttsStatus by mutableStateOf(TtsStatus.INITIALIZING)
    var ttsEngineLabel by mutableStateOf<String?>(null)
    var speaking by mutableStateOf(false)
    var lastError by mutableStateOf<String?>(null)

    private val appContext = context.applicationContext
    private val mainHandler = Handler(Looper.getMainLooper())
    private val soundPool: SoundPool?
    private var soundIds: Map<String, Int> = emptyMap()
    private var tts: TextToSpeech? = null
    private var focusRequest: AudioFocusRequest? = null
    private val systemAudio = context.getSystemService(Context.AUDIO_SERVICE) as? SystemAudioManager
    private var available = false
    private val activeStreams = mutableListOf<Int>()

    // 多引擎探测状态（全部在主线程回调，避免并发修改 Compose 状态）
    private var probing = false
    private var probeGeneration = 0
    private var candidates: List<TtsEngineCandidate> = emptyList()
    private var probeIndex = 0
    private var initializedEngineCount = 0
    private var lastProbeAtMs = 0L

    init {
        val attrs = AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_MEDIA)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
            .build()
        val pool = SoundPool.Builder().setMaxStreams(6).setAudioAttributes(attrs).build()
        val ids = mutableMapOf<String, Int>()
        for (name in SOUND_NAMES) {
            try {
                context.assets.openFd("audio/$name.wav").use { fd ->
                    ids[name] = pool.load(fd, 1)
                }
            } catch (_: Exception) {
                // 单个资产缺失不影响其余音效
            }
        }
        soundPool = pool
        soundIds = ids
        available = ids.isNotEmpty()

        retryTts()
    }

    /** 页面回到前台时自动补检一次（10 秒节流），用户装好中文声库后无需重启应用。 */
    fun retryTtsIfNeeded() {
        if (ttsStatus != TtsStatus.READY && !probing &&
            SystemClock.elapsedRealtime() - lastProbeAtMs > 10_000L
        ) {
            retryTts()
        }
    }

    /** 重新探测系统可用语音引擎（用户在系统设置下载中文声库/切换默认引擎后可手动调用）。 */
    fun retryTts() {
        if (probing) return
        probing = true
        lastProbeAtMs = SystemClock.elapsedRealtime()
        probeGeneration += 1
        val generation = probeGeneration
        stopSpeech()
        try {
            tts?.shutdown()
        } catch (_: Exception) {
            // 忽略旧引擎释放异常
        }
        tts = null
        ttsEngineLabel = null
        initializedEngineCount = 0
        ttsStatus = TtsStatus.INITIALIZING
        lastError = null

        val installed = try {
            val pm = appContext.packageManager
            pm.queryIntentServices(Intent(TextToSpeech.Engine.INTENT_ACTION_TTS_SERVICE), 0)
                .mapNotNull { info ->
                    val pkg = info.serviceInfo.packageName
                    val label = try {
                        info.serviceInfo.loadLabel(pm).toString()
                    } catch (_: Exception) {
                        pkg
                    }
                    TtsEngineCandidate(pkg, label)
                }
                .distinctBy { it.packageName }
        } catch (_: Exception) {
            emptyList()
        }
        candidates = orderEngines(installed)
        probeIndex = 0
        if (candidates.isEmpty()) finishProbe(generation) else probeNext(generation)
    }

    private fun probeNext(generation: Int) {
        if (generation != probeGeneration) return
        if (probeIndex >= candidates.size) {
            finishProbe(generation)
            return
        }
        val candidate = candidates[probeIndex]
        probeIndex += 1
        var engine: TextToSpeech? = null
        try {
            engine = TextToSpeech(appContext, { status ->
                mainHandler.post { onEngineInit(status, candidate, engine, generation) }
            }, candidate.packageName)
        } catch (_: Exception) {
            mainHandler.post { probeNext(generation) }
        }
    }

    private fun onEngineInit(
        status: Int,
        candidate: TtsEngineCandidate,
        engine: TextToSpeech?,
        generation: Int,
    ) {
        if (generation != probeGeneration) {
            try {
                engine?.shutdown()
            } catch (_: Exception) {
                // 忽略
            }
            return
        }
        if (status != TextToSpeech.SUCCESS || engine == null) {
            try {
                engine?.shutdown()
            } catch (_: Exception) {
                // 忽略
            }
            probeNext(generation)
            return
        }
        initializedEngineCount += 1

        var chosen: Locale? = null
        for (locale in CHINESE_LOCALES) {
            val result = try {
                engine.setLanguage(locale)
            } catch (_: Exception) {
                TextToSpeech.LANG_NOT_SUPPORTED
            }
            if (result == TextToSpeech.LANG_AVAILABLE ||
                result == TextToSpeech.LANG_COUNTRY_AVAILABLE ||
                result == TextToSpeech.LANG_COUNTRY_VAR_AVAILABLE
            ) {
                chosen = locale
                break
            }
        }

        if (chosen == null) {
            try {
                engine.shutdown()
            } catch (_: Exception) {
                // 忽略
            }
            probeNext(generation)
            return
        }

        // 若引擎列出声库，优先选用已安装的中文语音；列表为空时仍以 setLanguage 结果为准
        val voices = try {
            engine.voices?.toList()
        } catch (_: Exception) {
            null
        }
        val usableZhVoice = voices?.firstOrNull { voice ->
            isChineseLocale(voice.locale) &&
                TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED !in voice.features
        }
        if (usableZhVoice != null) {
            try {
                engine.setVoice(usableZhVoice)
            } catch (_: Exception) {
                // setLanguage 已生效，忽略个别语音对象不可指定
            }
        }

        engine.setSpeechRate(speechRate)
        engine.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
            override fun onStart(utteranceId: String?) {
                mainHandler.post { speaking = true }
            }
            override fun onDone(utteranceId: String?) {
                mainHandler.post { finishSpeech() }
            }
            @Suppress("DEPRECATION")
            override fun onError(utteranceId: String?) {
                mainHandler.post { finishSpeech() }
            }
        })
        tts = engine
        ttsEngineLabel = candidate.label
        ttsStatus = TtsStatus.READY
        lastError = null
        probing = false
    }

    private fun finishProbe(generation: Int) {
        if (generation != probeGeneration) return
        probing = false
        tts = null
        ttsEngineLabel = null
        ttsStatus = if (initializedEngineCount > 0) TtsStatus.MISSING_LANGUAGE else TtsStatus.UNAVAILABLE
        lastError = if (initializedEngineCount > 0) {
            "未检测到可用的中文语音：请在系统「文字转语音」设置中下载中文语音包或启用支持中文的引擎，安装后点「重新检测」"
        } else {
            "系统语音引擎均未能初始化：请在系统「文字转语音」设置中启用引擎后点「重新检测」"
        }
    }

    fun applySettings(settings: SettingsInfo) {
        soundEnabled = settings.soundEnabled
        sfxVolume = settings.sfxVolume.toFloat().coerceIn(0f, 1f)
        speechRate = settings.speechRate.toFloat().coerceIn(0.6f, 1.6f)
        tts?.setSpeechRate(speechRate)
    }

    fun play(name: String) {
        if (!soundEnabled || !available) return
        val id = soundIds[name] ?: return
        try {
            val streamId = soundPool?.play(id, sfxVolume, sfxVolume, 1, 0, 1f) ?: -1
            if (streamId > 0) {
                synchronized(activeStreams) { activeStreams.add(streamId) }
            }
        } catch (_: Exception) {
            // 音频输出不可用时静默降级
        }
    }

    fun stopSounds() {
        synchronized(activeStreams) {
            for (streamId in activeStreams) {
                try {
                    soundPool?.stop(streamId)
                } catch (_: Exception) {
                    // 忽略已结束的流
                }
            }
            activeStreams.clear()
        }
    }

    fun speak(script: SpeechScript): Boolean {
        stopSpeech()
        val engine = tts
        if (engine == null || ttsStatus != TtsStatus.READY) {
            lastError = when (ttsStatus) {
                TtsStatus.MISSING_LANGUAGE -> "未检测到可用的中文语音：请在系统「文字转语音」设置中下载中文语音包，安装后点「重新检测」"
                TtsStatus.INITIALIZING -> "系统语音正在探测可用引擎，请稍后再试"
                else -> "系统语音引擎暂不可用：请在系统「文字转语音」设置中启用引擎后点「重新检测」"
            }
            return false
        }
        val text = script.plainText.trim()
        if (text.isEmpty()) {
            lastError = "没有可朗读的内容"
            return false
        }
        requestFocus()
        engine.setSpeechRate(speechRate)
        val params = Bundle()
        val ok = engine.speak(text, TextToSpeech.QUEUE_FLUSH, params, UTTERANCE_ID)
        speaking = ok == TextToSpeech.SUCCESS
        if (!speaking) {
            lastError = "朗读启动失败（系统语音错误）"
            abandonFocus()
        } else {
            lastError = null
        }
        return speaking
    }

    fun stopSpeech() {
        try {
            tts?.stop()
        } catch (_: Exception) {
            // 忽略
        }
        finishSpeech()
    }

    private fun finishSpeech() {
        speaking = false
        abandonFocus()
    }

    private fun requestFocus() {
        val am = systemAudio ?: return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val req = AudioFocusRequest.Builder(SystemAudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
                .setAudioAttributes(
                    AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_MEDIA)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                        .build()
                )
                .build()
            focusRequest = req
            am.requestAudioFocus(req)
        } else {
            @Suppress("DEPRECATION")
            am.requestAudioFocus(
                { _ -> SystemAudioManager.AUDIOFOCUS_GAIN },
                SystemAudioManager.STREAM_MUSIC,
                SystemAudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK,
            )
        }
    }

    private fun abandonFocus() {
        val am = systemAudio ?: return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            focusRequest?.let { am.abandonAudioFocusRequest(it) }
            focusRequest = null
        } else {
            @Suppress("DEPRECATION")
            am.abandonAudioFocus(null)
        }
    }

    fun stopAll() {
        stopSounds()
        stopSpeech()
    }

    fun shutdown() {
        probeGeneration += 1
        probing = false
        stopAll()
        try {
            tts?.shutdown()
        } catch (_: Exception) {
            // 忽略
        }
        tts = null
        try {
            soundPool?.release()
        } catch (_: Exception) {
            // 忽略
        }
    }

    companion object {
        private const val UTTERANCE_ID = "iching_speech"
    }
}
