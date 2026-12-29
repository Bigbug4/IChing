package com.bigbug4.iching.ui.screens

import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.bigbug4.iching.AppViewModel
import com.bigbug4.iching.model.AnalysisInfo
import com.bigbug4.iching.model.ExportFile
import com.bigbug4.iching.model.HexagramInfo
import com.bigbug4.iching.model.ReadingDto
import com.bigbug4.iching.ui.components.HexagramDiagram
import com.bigbug4.iching.ui.components.SectionCard

@Composable
fun ResultScreen(vm: AppViewModel) {
    val reading = vm.reading ?: return
    val boot = vm.boot
    val context = LocalContext.current
    var exportMenu by remember { mutableStateOf(false) }
    var pendingExport by remember { mutableStateOf<ExportFile?>(null) }

    val exportLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.CreateDocument("*/*"),
    ) { uri ->
        val file = pendingExport
        if (uri != null && file != null) {
            try {
                context.contentResolver.openOutputStream(uri)?.use { output ->
                    output.write(file.content.toByteArray(Charsets.UTF_8))
                }
                vm.message = "已导出：${file.filename}"
            } catch (exc: Exception) {
                vm.message = "导出失败：${exc.message ?: exc.javaClass.simpleName}"
            }
        }
        pendingExport = null
    }

    BackHandler { vm.closeResult() }

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        Column(modifier = Modifier.fillMaxSize()) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .statusBarsPadding()
                    .padding(horizontal = 6.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                IconButton(onClick = { vm.closeResult() }) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                        contentDescription = "返回",
                        tint = MaterialTheme.colorScheme.onBackground,
                    )
                }
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = if (vm.resultFromHistory) "历史解读" else "解读结果",
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.onBackground,
                    )
                    Text(
                        text = if (vm.resultRecordId != null) "已保存 · 可随时在历史中回看" else "尚未保存",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                IconButton(onClick = { vm.toggleReadingSpeech() }) {
                    Icon(
                        imageVector = if (vm.audio.speaking) Icons.Filled.Stop else Icons.AutoMirrored.Filled.VolumeUp,
                        contentDescription = if (vm.audio.speaking) "停止朗读" else "朗读解读",
                        tint = MaterialTheme.colorScheme.primary,
                    )
                }
            }

            Column(
                modifier = Modifier
                    .weight(1f)
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                ReadingMetaCard(reading, vm)
                HexagramSummaryCard(reading, vm)
                FocusTextsCard(reading)
                ScriptureCard(reading)
                TransformCard(reading)
                reading.analysis?.let { AnalysisCard(it) }
                if (vm.boot?.settings?.onlineEnabled == true) {
                    OnlineCard(vm)
                }
                Column(modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp)) {
                    Text(
                        text = boot?.footer ?: "娱乐与文化参考 · 非科学决策依据",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = boot?.disclaimer.orEmpty(),
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }

            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .navigationBarsPadding()
                    .padding(horizontal = 12.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Button(
                    onClick = { vm.saveCurrent() },
                    enabled = vm.resultRecordId == null && !vm.resultBusy,
                    modifier = Modifier.weight(1f),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary,
                    ),
                ) {
                    Text(if (vm.resultRecordId != null) "已保存" else "保存")
                }
                OutlinedButton(
                    onClick = { vm.toggleFavorite() },
                    enabled = !vm.resultBusy,
                    modifier = Modifier.weight(1f),
                ) {
                    Text(if (vm.resultFavorite) "★ 已收藏" else "☆ 收藏")
                }
                Box(modifier = Modifier.weight(1f)) {
                    OutlinedButton(
                        onClick = { exportMenu = true },
                        enabled = !vm.resultBusy,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text("导出")
                    }
                    DropdownMenu(expanded = exportMenu, onDismissRequest = { exportMenu = false }) {
                        listOf("md" to "Markdown (.md)", "html" to "网页 (.html)", "json" to "JSON (.json)")
                            .forEach { (fmt, label) ->
                                DropdownMenuItem(
                                    text = { Text(label) },
                                    onClick = {
                                        exportMenu = false
                                        vm.renderExport(
                                            fmt = fmt,
                                            onReady = { file ->
                                                pendingExport = file
                                                try {
                                                    exportLauncher.launch(file.filename)
                                                } catch (exc: Exception) {
                                                    vm.message = "无法打开保存面板：${exc.message}"
                                                    pendingExport = null
                                                }
                                            },
                                            onError = { message -> vm.message = "生成导出内容失败：$message" },
                                        )
                                    },
                                )
                            }
                    }
                }
            }
        }
    }
}

@Composable
private fun ReadingMetaCard(reading: ReadingDto, vm: AppViewModel) {
    val boot = vm.boot
    SectionCard(title = "关注问题") {
        Text(
            text = reading.casting.question ?: "（未填写关注问题）",
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Spacer(Modifier.height(8.dp))
        val metaParts = buildList {
            add("领域：${boot?.let { vm.optionLabel(it.categories, reading.casting.category) } ?: reading.casting.category}")
            add("方式：${boot?.let { vm.optionLabel(it.methods, reading.casting.method) } ?: reading.casting.method}")
            if (reading.casting.seed != null) add("seed=${reading.casting.seed}（可复现）")
        }
        Text(
            text = metaParts.joinToString(" · "),
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(
            text = "时间：${reading.casting.createdAt.replace("T", " ").take(19)}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun HexagramSummaryCard(reading: ReadingDto, vm: AppViewModel) {
    val primary = reading.primary
    SectionCard(title = "卦象总览") {
        Row(verticalAlignment = Alignment.CenterVertically) {
            HexagramDiagram(
                lineValues = reading.casting.lines,
                modifier = Modifier.width(150.dp).height(132.dp),
                lineColor = MaterialTheme.colorScheme.onSurface,
                movingColor = MaterialTheme.colorScheme.primary,
                strokeWidth = 11.dp,
            )
            Spacer(Modifier.width(10.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "第${primary.number}卦",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(
                    text = primary.name,
                    style = MaterialTheme.typography.headlineMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    text = "${primary.upper}上 ${primary.lower}下 · ${primary.key}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(4.dp))
                val moving = reading.movingPositions
                Text(
                    text = if (moving.isEmpty()) "静卦 · 无动爻" else "动爻：" + moving.joinToString("、") { "第${it}爻" },
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium,
                    color = if (moving.isEmpty()) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.primary,
                )
            }
        }
        val changed = reading.changed
        if (changed != null) {
            Spacer(Modifier.height(10.dp))
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Spacer(Modifier.height(10.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "之卦（动爻变化后）",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(
                        text = "第${changed.number}卦 ${changed.name}",
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.secondary,
                    )
                    Text(
                        text = "${changed.upper}上 ${changed.lower}下",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                if (changed.lines.isNotEmpty()) {
                    // 之卦爻画由本卦动爻翻转得到
                    val changedValues = reading.casting.lines.map { value ->
                        when (value) {
                            6 -> 7
                            9 -> 8
                            else -> value
                        }
                    }
                    HexagramDiagram(
                        lineValues = changedValues,
                        modifier = Modifier.width(96.dp).height(92.dp),
                        lineColor = MaterialTheme.colorScheme.secondary,
                        movingColor = MaterialTheme.colorScheme.secondary,
                        strokeWidth = 8.dp,
                        movingDot = false,
                    )
                }
            }
        }
        Spacer(Modifier.height(8.dp))
        Text(
            text = "关键词：${primary.keywords.joinToString("、")}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun FocusTextsCard(reading: ReadingDto) {
    SectionCard(
        title = "取用依据",
        subtitle = "规则档案：${reading.ruleProfileId} v${reading.ruleProfileVersion}",
    ) {
        Text(
            text = "以下经文由规则引擎根据动爻数量确定性选取，可追溯。",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(8.dp))
        reading.focusTexts.forEach { item ->
            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                Text(
                    text = if (item.primary) "【主】" else "【辅】",
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.Bold,
                    color = if (item.primary) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.secondary,
                )
                Spacer(Modifier.width(4.dp))
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = item.label,
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(
                        text = item.text,
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                }
            }
        }
        val step = reading.trace.firstOrNull()
        if (step != null) {
            Spacer(Modifier.height(8.dp))
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Spacer(Modifier.height(8.dp))
            Text(
                text = "取用规则（${step.movingCount} 爻动）：${step.ruleText}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                text = "出处：${step.citation}",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun ScriptureCard(reading: ReadingDto) {
    val primary = reading.primary
    SectionCard(title = "本卦经文与白话", subtitle = "${primary.name} · 第${primary.number}卦") {
        Text("卦辞", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.secondary)
        Spacer(Modifier.height(2.dp))
        Text(primary.judgment, style = MaterialTheme.typography.bodyLarge)
        Spacer(Modifier.height(10.dp))
        Text("六爻（自下而上）", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.secondary)
        Spacer(Modifier.height(4.dp))
        primary.lines.forEachIndexed { index, line ->
            val lineNo = index + 1
            val moving = lineNo in reading.movingPositions
            Row(modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
                Text(
                    text = line,
                    style = MaterialTheme.typography.bodyMedium,
                    color = if (moving) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
                    modifier = Modifier.weight(1f),
                )
                if (moving) {
                    Text(
                        text = " ← 动",
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.primary,
                    )
                }
            }
        }
        primary.use?.let { use ->
            Spacer(Modifier.height(4.dp))
            Text(use, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.secondary)
        }
        Spacer(Modifier.height(10.dp))
        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
        Spacer(Modifier.height(10.dp))
        Text("白话解释", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.secondary)
        Spacer(Modifier.height(2.dp))
        Text(primary.translation, style = MaterialTheme.typography.bodyLarge)
        Spacer(Modifier.height(8.dp))
        Text(
            text = "核心启示：${primary.insight}",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}

@Composable
private fun TransformCard(reading: ReadingDto) {
    SectionCard(title = "卦象关系", subtitle = "错卦（六爻全反）· 综卦（上下颠倒）· 互卦（二三四 / 三四五爻）") {
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            reading.cuo?.let { RelationRow("错卦", it) }
            reading.zong?.let { RelationRow("综卦", it) }
            reading.hu?.let { RelationRow("互卦", it) }
        }
    }
}

@Composable
private fun RelationRow(label: String, hexagram: HexagramInfo) {
    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 2.dp)) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.width(52.dp),
        )
        Text(
            text = "第${hexagram.number}卦 ${hexagram.name}",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}

@Composable
private fun AnalysisCard(analysis: AnalysisInfo) {
    SectionCard(title = "定向分析 · ${analysis.title}", subtitle = "以下为文化视角的反思提示，非结论性判断") {
        if (analysis.intro.isNotBlank()) {
            Text(analysis.intro, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(6.dp))
        }
        if (analysis.perspective.isNotBlank()) {
            Text(
                text = "观察视角",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.secondary,
            )
            Text(analysis.perspective, style = MaterialTheme.typography.bodyMedium)
            Spacer(Modifier.height(6.dp))
        }
        if (analysis.reflectionQuestions.isNotEmpty()) {
            Text(
                text = "反思问题",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.secondary,
            )
            analysis.reflectionQuestions.forEach { question ->
                Text("· $question", style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(vertical = 2.dp))
            }
            Spacer(Modifier.height(6.dp))
        }
        if (analysis.actionTips.isNotEmpty()) {
            Text(
                text = "行动提示",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.secondary,
            )
            analysis.actionTips.forEach { tip ->
                Text("· $tip", style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(vertical = 2.dp))
            }
            Spacer(Modifier.height(6.dp))
        }
        analysis.disclaimers.forEach { text ->
            Text(
                text = text,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
    }
}

@Composable
private fun OnlineCard(vm: AppViewModel) {
    val result = vm.onlineResult
    SectionCard(
        title = "在线拓展（AI 生成，可选）",
        subtitle = "只追加、不替换离线经文与模板解读 · 失败不影响离线结果",
    ) {
        when {
            result == null -> {
                Text(
                    text = "点击后将把关注问题与本卦取用文本发送至你配置的服务端点；未开启或断网时离线解读不受影响。",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(8.dp))
                Button(
                    onClick = { vm.enhanceOnline() },
                    enabled = !vm.onlineBusy,
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary,
                    ),
                ) {
                    Text(if (vm.onlineBusy) "生成中…" else "生成在线拓展")
                }
                if (vm.onlineBusy) {
                    Spacer(Modifier.height(8.dp))
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                }
                vm.onlineError?.let { err ->
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = "在线拓展未完成：$err（离线解读不受影响）",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            result.ok -> {
                Text(
                    text = result.notice,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.primary,
                )
                Spacer(Modifier.height(6.dp))
                Text(
                    text = result.text,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Spacer(Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    OutlinedButton(
                        onClick = { vm.enhanceOnline() },
                        enabled = !vm.onlineBusy,
                    ) {
                        Text(if (vm.onlineBusy) "生成中…" else "重新生成")
                    }
                    OutlinedButton(onClick = { vm.clearOnlineResult() }) {
                        Text("清除")
                    }
                }
                if (vm.onlineBusy) {
                    Spacer(Modifier.height(8.dp))
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                }
            }
            else -> {
                Text(
                    text = result.notice,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.primary,
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    text = "在线拓展未完成：${result.errorMessage}（离线解读不受影响）",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(8.dp))
                OutlinedButton(
                    onClick = { vm.enhanceOnline() },
                    enabled = !vm.onlineBusy,
                ) {
                    Text(if (vm.onlineBusy) "生成中…" else "重试")
                }
            }
        }
    }
}
