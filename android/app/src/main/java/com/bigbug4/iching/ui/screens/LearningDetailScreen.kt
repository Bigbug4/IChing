package com.bigbug4.iching.ui.screens

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material.icons.outlined.StarBorder
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.bigbug4.iching.LearningViewModel
import com.bigbug4.iching.model.LearningBrief
import com.bigbug4.iching.model.LearningDetail
import com.bigbug4.iching.model.LearningNote
import com.bigbug4.iching.model.keyToLineValues
import com.bigbug4.iching.ui.components.HexagramDiagram
import com.bigbug4.iching.ui.components.SectionCard

private val RELATION_LABELS = listOf(
    "cuo" to "错卦",
    "zong" to "综卦",
    "hu" to "互卦",
)

@Composable
fun LearningDetailScreen(lvm: LearningViewModel, detail: LearningDetail) {
    val h = detail.hexagram
    BackHandler { lvm.closeDetail() }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 6.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            IconButton(onClick = { lvm.closeDetail() }) {
                Icon(
                    imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                    contentDescription = "返回",
                    tint = MaterialTheme.colorScheme.onBackground,
                )
            }
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "第${h.number}卦 ${h.name}",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onBackground,
                )
                Text(
                    text = "${h.upper}上${h.lower}下 · ${h.key} · 已读 ${detail.readCount} 次",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            IconButton(onClick = { lvm.toggleDetailSpeech() }) {
                Icon(
                    imageVector = if (lvm.audio.speaking) Icons.Filled.Stop else Icons.AutoMirrored.Filled.VolumeUp,
                    contentDescription = if (lvm.audio.speaking) "停止朗读" else "朗读本卦",
                    tint = MaterialTheme.colorScheme.primary,
                )
            }
            IconButton(onClick = { lvm.toggleBookmark() }) {
                Icon(
                    imageVector = if (detail.bookmarked) Icons.Filled.Star else Icons.Outlined.StarBorder,
                    contentDescription = if (detail.bookmarked) "取消书签" else "加书签",
                    tint = if (detail.bookmarked) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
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
            SectionCard(title = "卦象概览", subtitle = "学习模式只读内容包，不构成决策建议") {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    HexagramDiagram(
                        lineValues = keyToLineValues(h.key),
                        modifier = Modifier.width(104.dp).height(132.dp),
                        lineColor = MaterialTheme.colorScheme.onSurface,
                        movingColor = MaterialTheme.colorScheme.primary,
                        strokeWidth = 9.dp,
                        movingDot = false,
                    )
                    Spacer(Modifier.width(16.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            text = "第${h.number}卦",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Text(
                            text = h.name,
                            style = MaterialTheme.typography.headlineMedium,
                            color = MaterialTheme.colorScheme.primary,
                        )
                        Text(
                            text = "${h.upper}上${h.lower}下 · ${h.key}",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                        Text(
                            text = "关键词：" + h.keywords.joinToString(" / "),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.secondary,
                        )
                    }
                }
            }

            RelationChips(detail.transforms, onOpen = { key -> lvm.openDetail(key) })

            SectionCard(title = "经文（通行本《周易》）", subtitle = "卦辞、爻辞与用九用六原文") {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "卦辞：${h.judgment}",
                        style = MaterialTheme.typography.bodyLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    h.lines.forEach { line ->
                        Text(
                            text = line,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                    if (!h.use.isNullOrBlank()) {
                        Text(
                            text = h.use,
                            style = MaterialTheme.typography.bodyMedium,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                }
            }

            SectionCard(title = "白话与象传", subtitle = "现代通俗解读，非经文原义") {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = h.translation,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    if (!h.xiang.isNullOrBlank()) {
                        Text(
                            text = "象：${h.xiang}",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }

            SectionCard(title = "关键词与核心启示", subtitle = "源自《六十四卦.md》，非经文原义") {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = "关键词：" + h.keywords.joinToString(" / "),
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.secondary,
                    )
                    Text(
                        text = h.insight,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                }
            }

            NotesCard(lvm = lvm, hexKey = h.key, notes = detail.notes)

            val sourceText = h.source.values.filter { it.isNotBlank() }.joinToString("；")
            if (sourceText.isNotBlank()) {
                Text(
                    text = "来源：$sourceText",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Text(
                text = detail.disclaimer,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(bottom = 20.dp),
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun RelationChips(transforms: Map<String, LearningBrief>, onOpen: (String) -> Unit) {
    SectionCard(title = "卦象关系", subtitle = "引擎实时计算 · 点击可跳转阅读") {
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            RELATION_LABELS.forEach { (role, label) ->
                val target = transforms[role] ?: return@forEach
                FilterChip(
                    selected = false,
                    onClick = { onOpen(target.key) },
                    label = {
                        Text(
                            text = "$label：${target.name}（${target.key}）",
                            style = MaterialTheme.typography.labelMedium,
                        )
                    },
                    colors = FilterChipDefaults.filterChipColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant,
                        labelColor = MaterialTheme.colorScheme.onSurface,
                    ),
                )
            }
        }
    }
}

@Composable
private fun NotesCard(lvm: LearningViewModel, hexKey: String, notes: List<LearningNote>) {
    var noteText by remember(hexKey) { mutableStateOf("") }
    SectionCard(title = "我的笔记", subtitle = "仅保存在本机学习库（learning.db），不写入推演历史") {
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedTextField(
                value = noteText,
                onValueChange = { if (it.length <= 2000) noteText = it },
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("写下你的阅读心得（不超过 2000 字）", style = MaterialTheme.typography.bodySmall) },
                minLines = 3,
                maxLines = 6,
            )
            Row(verticalAlignment = Alignment.CenterVertically) {
                Button(
                    onClick = {
                        lvm.addNote(noteText) { noteText = "" }
                    },
                    enabled = noteText.isNotBlank(),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary,
                    ),
                ) {
                    Text("保存笔记")
                }
                Spacer(Modifier.width(8.dp))
                Text(
                    text = "${noteText.length} / 2000",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            if (notes.isEmpty()) {
                Text(
                    text = "（暂无笔记）",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            } else {
                notes.forEach { note ->
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        shape = MaterialTheme.shapes.small,
                    ) {
                        Row(
                            modifier = Modifier.padding(start = 10.dp, end = 4.dp, top = 6.dp, bottom = 6.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = note.text,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurface,
                                )
                                Text(
                                    text = note.updatedAt.take(16).replace('T', ' '),
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                            TextButton(onClick = { lvm.deleteNote(note.id) }) {
                                Text("删除", color = MaterialTheme.colorScheme.primary)
                            }
                        }
                    }
                }
            }
        }
    }
}
