package com.bigbug4.iching.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import com.bigbug4.iching.LearningViewModel
import com.bigbug4.iching.model.LearningBrief
import com.bigbug4.iching.model.LearningRelations
import com.bigbug4.iching.model.LearningRelationStats
import com.bigbug4.iching.model.keyToLineValues
import com.bigbug4.iching.ui.components.HexagramDiagram
import com.bigbug4.iching.ui.components.SectionCard

private val RELATIONS = listOf(
    Triple("cuo", "错卦（旁通）", "六爻阴阳全部反转"),
    Triple("zong", "综卦（覆卦）", "整卦上下颠倒"),
    Triple("hu", "互卦", "二三四爻为下互、三四五爻为上互"),
)

@Composable
fun RelationsTab(lvm: LearningViewModel, footer: String) {
    LaunchedEffect(Unit) { lvm.ensureCatalog() }
    val rel = lvm.relations
    if (rel == null) {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            CircularProgressIndicator()
        }
        return
    }
    var pickerOpen by remember { mutableStateOf(false) }
    if (pickerOpen) {
        HexagramPickerDialog(
            all = lvm.allItems,
            currentKey = rel.current?.key,
            onDismiss = { pickerOpen = false },
            onPick = { key ->
                pickerOpen = false
                lvm.loadRelations(key)
            },
        )
    }
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        SectionCard(title = "选择本卦", subtitle = "错 / 综 / 互卦由卦象变换引擎实时计算，不依赖手写关系表") {
            OutlinedButton(
                onClick = { pickerOpen = true },
                modifier = Modifier.fillMaxWidth(),
            ) {
                val cur = rel.current
                Text(
                    text = if (cur != null) "第${cur.number}卦 ${cur.name}（${cur.key}）" else "选择一卦",
                    style = MaterialTheme.typography.titleMedium,
                )
            }
            if (rel.current != null) {
                Spacer(Modifier.height(10.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    HexagramDiagram(
                        lineValues = keyToLineValues(rel.current.key),
                        modifier = Modifier.width(64.dp).height(84.dp),
                        lineColor = MaterialTheme.colorScheme.onSurface,
                        movingColor = MaterialTheme.colorScheme.primary,
                        strokeWidth = 7.dp,
                        movingDot = false,
                    )
                    Spacer(Modifier.width(12.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(
                            text = "第${rel.current.number}卦 ${rel.current.name}",
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.primary,
                        )
                        Text(
                            text = "${rel.current.upper}上${rel.current.lower}下 · ${rel.current.key}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        TextButton(onClick = { lvm.openDetail(rel.current.key) }) {
                            Text("在阅读器中查看")
                        }
                    }
                }
            }
        }

        RELATIONS.forEach { (role, title, desc) ->
            val target = rel.target(role)
            if (target != null) {
                RelationCard(role = role, title = title, desc = desc, target = target, onOpen = { lvm.openDetail(target.key) })
            }
        }

        StatsCard(rel.stats, onOpen = { key -> lvm.openDetail(key) })

        Text(
            text = footer,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(bottom = 16.dp),
        )
    }
}

@Composable
private fun RelationCard(
    role: String,
    title: String,
    desc: String,
    target: LearningBrief,
    onOpen: () -> Unit,
) {
    SectionCard(title = title, subtitle = desc) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            HexagramDiagram(
                lineValues = keyToLineValues(target.key),
                modifier = Modifier.width(64.dp).height(84.dp),
                lineColor = MaterialTheme.colorScheme.onSurface,
                movingColor = MaterialTheme.colorScheme.primary,
                strokeWidth = 7.dp,
                movingDot = false,
            )
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = "${if (role == "hu") "互卦" else if (role == "cuo") "错卦" else "综卦"}：第${target.number}卦 ${target.name}",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = "${target.upper}上${target.lower}下 · ${target.key}",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(
                    text = target.keywords.joinToString(" / "),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.secondary,
                )
            }
            TextButton(onClick = onOpen) { Text("查看") }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun StatsCard(stats: LearningRelationStats, onOpen: (String) -> Unit) {
    SectionCard(title = "六十四卦关系性质", subtitle = "由引擎计算") {
        Text(
            text = "总计 ${stats.total} 卦：错卦 ${stats.cuoPairs} 对；" +
                "综卦 ${stats.zongPairs} 组（其中 ${stats.selfZong.size} 个自综卦 + 其余互综）；互卦 ${stats.total} 组。",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Spacer(Modifier.height(6.dp))
        Text(
            text = "自综卦（上下颠倒后仍是本卦）：",
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(4.dp))
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            stats.selfZong.forEach { brief ->
                AssistChip(
                    onClick = { onOpen(brief.key) },
                    label = { Text(brief.shortName, style = MaterialTheme.typography.labelMedium) },
                )
            }
        }
    }
}

@Composable
private fun HexagramPickerDialog(
    all: List<LearningBrief>,
    currentKey: String?,
    onDismiss: () -> Unit,
    onPick: (String) -> Unit,
) {
    var query by remember { mutableStateOf("") }
    val q = query.trim()
    val filtered = remember(all, q) {
        if (q.isEmpty()) all else all.filter {
            it.name.contains(q, ignoreCase = true) ||
                it.key.contains(q) ||
                it.number.toString() == q ||
                it.upper.contains(q) ||
                it.lower.contains(q)
        }
    }
    Dialog(onDismissRequest = onDismiss) {
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = MaterialTheme.shapes.large,
            color = MaterialTheme.colorScheme.surface,
            tonalElevation = 4.dp,
        ) {
            Column(modifier = Modifier.padding(16.dp)) {
                Text(
                    text = "选择本卦",
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Spacer(Modifier.height(8.dp))
                OutlinedTextField(
                    value = query,
                    onValueChange = { query = it },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    placeholder = { Text("卦名 / 卦序 / key / 上下卦", style = MaterialTheme.typography.bodySmall) },
                )
                Spacer(Modifier.height(8.dp))
                if (all.isEmpty()) {
                    Box(
                        modifier = Modifier.fillMaxWidth().height(120.dp),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text("正在加载六十四卦…", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                } else {
                    LazyColumn(
                        modifier = Modifier.heightIn(max = 420.dp),
                        verticalArrangement = Arrangement.spacedBy(2.dp),
                    ) {
                        items(filtered, key = { it.key }) { item ->
                            val selected = item.key == currentKey
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clickable { onPick(item.key) }
                                    .padding(horizontal = 6.dp, vertical = 9.dp),
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    text = "第${item.number}卦  ${item.name}",
                                    style = MaterialTheme.typography.bodyLarge,
                                    fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal,
                                    color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier.weight(1f),
                                )
                                Text(
                                    text = item.key,
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                        if (filtered.isEmpty()) {
                            item {
                                Text(
                                    text = "未找到匹配的卦",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.padding(12.dp),
                                )
                            }
                        }
                    }
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.End,
                ) {
                    TextButton(onClick = onDismiss) { Text("关闭") }
                }
            }
        }
    }
}
