package com.bigbug4.iching.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager as SystemAudioManager
import android.media.SoundPool
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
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
    var speaking by mutableStateOf(false)
    var lastError by mutableStateOf<String?>(null)

    private val mainHandler = Handler(Looper.getMainLooper())
    private val soundPool: SoundPool?
    private var soundIds: Map<String, Int> = emptyMap()
    private var tts: TextToSpeech? = null
    private var focusRequest: AudioFocusRequest? = null
    private val systemAudio = context.getSystemService(Context.AUDIO_SERVICE) as? SystemAudioManager
    private var available = false
    private val activeStreams = mutableListOf<Int>()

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

        try {
            tts = TextToSpeech(context.applicationContext, { status ->
                mainHandler.post { onTtsInit(status) }
            })
        } catch (_: Exception) {
            ttsStatus = TtsStatus.UNAVAILABLE
            tts = null
        }
    }

    private fun onTtsInit(status: Int) {
        val engine = tts
        if (status != TextToSpeech.SUCCESS || engine == null) {
            ttsStatus = TtsStatus.UNAVAILABLE
            lastError = "系统语音引擎初始化失败"
            return
        }
        val langResult = engine.setLanguage(Locale.SIMPLIFIED_CHINESE)
        ttsStatus = if (langResult == TextToSpeech.LANG_AVAILABLE ||
            langResult == TextToSpeech.LANG_COUNTRY_AVAILABLE ||
            langResult == TextToSpeech.LANG_COUNTRY_VAR_AVAILABLE
        ) {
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
            TtsStatus.READY
        } else {
            lastError = "设备缺少中文语音包，请在系统「文字转语音」设置中安装"
            TtsStatus.MISSING_LANGUAGE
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
                TtsStatus.MISSING_LANGUAGE -> "设备缺少中文语音包，请在系统「文字转语音」设置中安装"
                TtsStatus.INITIALIZING -> "系统语音正在初始化，请稍后再试"
                else -> "当前设备不支持中文语音朗读"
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
