package com.bigbug4.iching.bridge

import android.content.Context
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONObject
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException

/**
 * Chaquopy 封装：Kotlin 只通过 [call] 调用 Python 的 `iching.mobile.bridge.handle`。
 *
 * - 单线程执行器串行访问 CPython，避免多线程同时进入 Python 解释器；
 * - 统一解析 `{"ok": true, "data": ...}` / `{"ok": false, "error": {...}}` 信封；
 * - 任何异常都在此转换为错误结果，不向 UI 抛异常。
 */
object PythonBridge {
    private val executor = Executors.newSingleThreadExecutor { runnable ->
        Thread(runnable, "iching-python").apply { isDaemon = true }
    }

    @Volatile
    private var started = false

    data class Response(
        val ok: Boolean,
        val data: JSONObject?,
        val code: String?,
        val message: String?,
    ) {
        fun requireData(): JSONObject = data ?: JSONObject()
    }

    private fun ensureStarted(context: Context) {
        if (started) return
        synchronized(this) {
            if (!started) {
                if (!Python.isStarted()) {
                    Python.start(AndroidPlatform(context.applicationContext))
                }
                started = true
            }
        }
    }

    fun call(
        context: Context,
        method: String,
        payload: JSONObject? = null,
        timeoutSeconds: Long = 60,
    ): Response {
        return try {
            ensureStarted(context)
            val task = Callable {
                val module = Python.getInstance().getModule("iching.mobile.bridge")
                val raw = module.callAttr("handle", method, payload?.toString() ?: "").toString()
                parse(raw)
            }
            val future = executor.submit(task)
            try {
                future.get(timeoutSeconds, TimeUnit.SECONDS)
            } catch (e: TimeoutException) {
                future.cancel(true)
                Response(false, null, "timeout", "Python 调用超时（${timeoutSeconds}s）")
            }
        } catch (e: Exception) {
            Response(false, null, "bridge_exception", e.message ?: e.javaClass.simpleName)
        }
    }

    private fun parse(raw: String): Response {
        return try {
            val root = JSONObject(raw)
            if (root.optBoolean("ok", false)) {
                Response(true, root.optJSONObject("data"), null, null)
            } else {
                val error = root.optJSONObject("error")
                Response(
                    false,
                    null,
                    error?.optString("code") ?: "unknown_error",
                    error?.optString("message") ?: "未知错误",
                )
            }
        } catch (e: Exception) {
            Response(false, null, "invalid_response", "无法解析 Python 返回：${raw.take(200)}")
        }
    }

    /** 供单元测试注入桩实现时使用（不启动 CPython）。 */
    internal fun <T> runOnPythonThread(block: () -> T): T = executor.submit(Callable { block() }).get(15, TimeUnit.SECONDS)
}
