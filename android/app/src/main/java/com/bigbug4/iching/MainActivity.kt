package com.bigbug4.iching

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.bigbug4.iching.bridge.PythonBridge
import com.bigbug4.iching.ui.theme.IChingTheme
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.io.File

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            IChingTheme {
                Surface(
                    modifier = Modifier.fillMaxSize(),
                    color = MaterialTheme.colorScheme.background,
                ) {
                    HomeScreen()
                }
            }
        }
    }
}

private data class BootstrapState(
    val loading: Boolean = true,
    val error: String? = null,
    val contentVersion: String = "",
    val appVersion: String = "",
    val hexagramCount: Int = 0,
    val disclaimer: String = "",
    val footer: String = "",
    val smoke: String = "",
)

private data class TrialState(
    val loading: Boolean = false,
    val primaryName: String = "",
    val primaryNumber: Int = 0,
    val lines: List<Int> = emptyList(),
    val changedName: String = "无（静卦）",
    val error: String? = null,
)

@Composable
private fun HomeScreen() {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var boot by remember { mutableStateOf(BootstrapState()) }
    var trial by remember { mutableStateOf(TrialState()) }

    LaunchedEffect(Unit) {
        val result = withContext(Dispatchers.IO) {
            val dataDir = File(context.filesDir, "iching").absolutePath
            val configDir = File(context.filesDir, "config").absolutePath
            val payload = JSONObject()
                .put("data_dir", dataDir)
                .put("config_dir", configDir)
            val bootResponse = PythonBridge.call(context, "bootstrap", payload, timeoutSeconds = 60)
            if (!bootResponse.ok) {
                return@withContext BootstrapState(
                    loading = false,
                    error = "${bootResponse.code}: ${bootResponse.message}",
                )
            }
            val data = bootResponse.requireData()
            val smokeResponse = PythonBridge.call(context, "smoke_test", timeoutSeconds = 60)
            val smokeText = if (smokeResponse.ok) {
                val checks = smokeResponse.requireData().optJSONObject("checks")
                "通过 · 64 卦加载、种子 42 → 第${checks?.optInt("seed42_number")}卦 " +
                    checks?.optString("seed42_primary") + "、Markdown 导出正常"
            } else {
                "失败 · ${smokeResponse.code}: ${smokeResponse.message}"
            }
            BootstrapState(
                loading = false,
                contentVersion = data.optString("content_version"),
                appVersion = data.optString("app_version"),
                hexagramCount = data.optInt("hexagram_count"),
                disclaimer = data.optString("disclaimer"),
                footer = data.optString("footer"),
                smoke = smokeText,
            )
        }
        boot = result
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .safeDrawingPadding()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp, vertical = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Spacer(Modifier.height(12.dp))
        Text(
            text = "易",
            style = MaterialTheme.typography.headlineLarge,
            color = MaterialTheme.colorScheme.primary,
        )
        Spacer(Modifier.height(4.dp))
        Text(
            text = "易经占卜",
            style = MaterialTheme.typography.headlineLarge,
            color = MaterialTheme.colorScheme.onBackground,
        )
        Text(
            text = "文化学习与自我反思",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(20.dp))

        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surface,
                contentColor = MaterialTheme.colorScheme.onSurface,
            ),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
        ) {
            Column(Modifier.padding(18.dp)) {
                Text("共享引擎 · M1 桥接自检", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(10.dp))
                if (boot.loading) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        CircularProgressIndicator(modifier = Modifier.height(20.dp))
                        Spacer(Modifier.width(12.dp))
                        Text("正在加载 Python 核心与内容包…", style = MaterialTheme.typography.bodyMedium)
                    }
                } else if (boot.error != null) {
                    Text(
                        text = "初始化失败：${boot.error}",
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                } else {
                    KeyValue("内容版本", "v${boot.contentVersion}")
                    KeyValue("卦象数量", "${boot.hexagramCount} 卦")
                    KeyValue("引擎自检", boot.smoke)
                    KeyValue("核心版本", "v${boot.appVersion}")
                    Spacer(Modifier.height(8.dp))
                    Text(
                        text = "核心逻辑与内容包直接复用桌面版仓库，不重复实现规则。",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }

        Spacer(Modifier.height(16.dp))

        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(
                containerColor = MaterialTheme.colorScheme.surface,
                contentColor = MaterialTheme.colorScheme.onSurface,
            ),
            elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
        ) {
            Column(Modifier.padding(18.dp)) {
                Text("桥接起卦演示（seed=42）", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(6.dp))
                Text(
                    "调用 AppService.cast 走完三钱法、规则取用与定向分析，验证 Kotlin → Python → JSON 全链路。",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(12.dp))
                if (trial.loading) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        CircularProgressIndicator(modifier = Modifier.height(20.dp))
                        Spacer(Modifier.width(12.dp))
                        Text("起卦中…", style = MaterialTheme.typography.bodyMedium)
                    }
                } else if (trial.error != null) {
                    Text(
                        text = "起卦失败：${trial.error}",
                        color = MaterialTheme.colorScheme.error,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                } else if (trial.primaryName.isNotEmpty()) {
                    Text(
                        text = "第${trial.primaryNumber}卦  ${trial.primaryName}",
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.primary,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = "六爻（初→上）：${trial.lines.joinToString(" · ")}",
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    Text(
                        text = "之卦：${trial.changedName}",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                Spacer(Modifier.height(12.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Button(
                        onClick = {
                            trial = TrialState(loading = true)
                            scope.launch {
                                val next = withContext(Dispatchers.IO) {
                                    val payload = JSONObject()
                                        .put("question", "M1 桥接演示")
                                        .put("category", "general")
                                        .put("method", "coins3")
                                        .put("rule_profile_id", "zhuxi")
                                        .put("seed_text", "42")
                                    val response = PythonBridge.call(context, "cast", payload, timeoutSeconds = 60)
                                    if (!response.ok) {
                                        return@withContext TrialState(
                                            loading = false,
                                            error = "${response.code}: ${response.message}",
                                        )
                                    }
                                    val snapshot = response.requireData().optJSONObject("reading")
                                    val primary = snapshot?.optJSONObject("primary")
                                    val changed = snapshot?.optJSONObject("changed")
                                    val linesJson = snapshot?.optJSONObject("casting")?.optJSONArray("lines")
                                    val lines = buildList {
                                        if (linesJson != null) {
                                            for (i in 0 until linesJson.length()) add(linesJson.getInt(i))
                                        }
                                    }
                                    TrialState(
                                        loading = false,
                                        primaryName = primary?.optString("name") ?: "",
                                        primaryNumber = primary?.optInt("number") ?: 0,
                                        lines = lines,
                                        changedName = changed?.optString("name") ?: "无（静卦）",
                                    )
                                }
                                trial = next
                            }
                        },
                        enabled = !boot.loading && boot.error == null && !trial.loading,
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.primary,
                            contentColor = MaterialTheme.colorScheme.onPrimary,
                        ),
                    ) {
                        Text("试起一卦")
                    }
                    OutlinedButton(
                        onClick = {
                            trial = TrialState()
                        },
                        enabled = !trial.loading && trial.primaryName.isNotEmpty(),
                        modifier = Modifier.weight(1f),
                    ) {
                        Text("清空演示")
                    }
                }
            }
        }

        Spacer(Modifier.height(20.dp))
        Text(
            text = boot.footer.ifBlank { "娱乐与文化参考 · 非科学决策依据" },
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
        if (boot.disclaimer.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(
                text = boot.disclaimer,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }
        Spacer(Modifier.height(16.dp))
    }
}

@Composable
private fun KeyValue(label: String, value: String) {
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.width(76.dp),
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
            modifier = Modifier.weight(1f),
        )
    }
}
