package com.bigbug4.iching.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.StarBorder
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.bigbug4.iching.AppViewModel
import com.bigbug4.iching.model.HistoryItem
import com.bigbug4.iching.ui.components.HexagramDiagram

@Composable
fun HistoryScreen(vm: AppViewModel, favoritesOnly: Boolean) {
    val items = if (favoritesOnly) vm.favorites else vm.history
    val boot = vm.boot
    var pendingDelete by remember { mutableStateOf<HistoryItem?>(null) }

    Column(modifier = Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
        Spacer(Modifier.height(12.dp))
        Text(
            text = if (favoritesOnly) "收藏" else "历史记录",
            style = MaterialTheme.typography.headlineMedium,
            color = MaterialTheme.colorScheme.onBackground,
        )
        Text(
            text = if (favoritesOnly) "已收藏的解读，按收藏时间倒序" else "所有解读均以完整快照保存，内容升级不影响旧记录",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(10.dp))
        if (!favoritesOnly) {
            OutlinedTextField(
                value = vm.historySearch,
                onValueChange = { vm.updateHistorySearch(it) },
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("搜索问题、本卦或之卦名") },
                singleLine = true,
            )
            Spacer(Modifier.height(8.dp))
        }
        if (vm.historyLoading) {
            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
            Spacer(Modifier.height(8.dp))
        }
        if (vm.historyError != null) {
            Text(
                text = "读取失败：${vm.historyError}",
                color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodyMedium,
            )
            OutlinedButton(onClick = { vm.refreshHistory() }) { Text("重试") }
            Spacer(Modifier.height(8.dp))
        }
        if (items.isEmpty() && !vm.historyLoading) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(
                        text = if (favoritesOnly) "还没有收藏" else "还没有历史记录",
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Spacer(Modifier.height(6.dp))
                    Text(
                        text = if (favoritesOnly) "在解卦结果页点击「收藏」即可保存到这里" else "起卦后点击「保存」，记录会出现在这里",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(bottom = 16.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(items = items, key = { it.id }) { item ->
                    HistoryCard(
                        item = item,
                        categoryLabel = boot?.let { vm.optionLabel(it.categories, item.category) } ?: item.category,
                        onClick = { vm.openHistory(item.id) },
                        onToggleFavorite = { vm.toggleFavoriteFor(item) },
                        onDelete = { pendingDelete = item },
                    )
                }
            }
        }
    }

    pendingDelete?.let { target ->
        AlertDialog(
            onDismissRequest = { pendingDelete = null },
            title = { Text("删除记录") },
            text = { Text("确定删除这条解读记录？此操作不可撤销。") },
            confirmButton = {
                TextButton(onClick = {
                    pendingDelete = null
                    vm.deleteRecord(target.id)
                }) { Text("删除", color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = {
                TextButton(onClick = { pendingDelete = null }) { Text("取消") }
            },
        )
    }
}

@Composable
private fun HistoryCard(
    item: HistoryItem,
    categoryLabel: String,
    onClick: () -> Unit,
    onToggleFavorite: () -> Unit,
    onDelete: () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface,
            contentColor = MaterialTheme.colorScheme.onSurface,
        ),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(start = 12.dp, top = 10.dp, bottom = 10.dp, end = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            HexagramDiagram(
                lineValues = summaryToLines(item),
                modifier = Modifier.width(40.dp).height(48.dp),
                lineColor = MaterialTheme.colorScheme.onSurface,
                movingColor = MaterialTheme.colorScheme.primary,
                strokeWidth = 4.dp,
                movingDot = false,
            )
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = item.primaryName,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.primary,
                        maxLines = 1,
                    )
                    if (item.changedName.isNotBlank()) {
                        Text(
                            text = " → ${item.changedName}",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.secondary,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                if (!item.question.isNullOrBlank()) {
                    Text(
                        text = item.question,
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                Text(
                    text = "$categoryLabel · ${item.createdAt.replace("T", " ").take(16)}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            IconButton(onClick = onToggleFavorite) {
                Icon(
                    imageVector = if (item.favorite) Icons.Filled.Star else Icons.Outlined.StarBorder,
                    contentDescription = if (item.favorite) "取消收藏" else "收藏",
                    tint = if (item.favorite) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            IconButton(onClick = onDelete) {
                Icon(
                    imageVector = Icons.Outlined.Delete,
                    contentDescription = "删除",
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

/** 历史摘要只有六位二进制 key 与动爻列表，这里还原为 6/7/8/9 以便绘制。 */
private fun summaryToLines(item: HistoryItem): List<Int> {
    val moving = item.movingCsv.split(",").mapNotNull { it.trim().toIntOrNull() }.toSet()
    val bitsBottomUp = item.primaryKey.reversed()
    return bitsBottomUp.mapIndexed { index, bit ->
        val isYang = bit == '1'
        val isMoving = (index + 1) in moving
        when {
            isYang && isMoving -> 9
            isYang -> 7
            isMoving -> 6
            else -> 8
        }
    }
}
