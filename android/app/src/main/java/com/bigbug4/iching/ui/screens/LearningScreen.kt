package com.bigbug4.iching.ui.screens

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Download
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.filled.Stop
import androidx.compose.material.icons.automirrored.filled.VolumeUp
import androidx.compose.material3.IconButton
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.PrimaryTabRow
import androidx.compose.material3.Tab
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import android.app.Application
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewmodel.compose.viewModel
import com.bigbug4.iching.AppViewModel
import com.bigbug4.iching.LearningTab
import com.bigbug4.iching.LearningViewModel
import com.bigbug4.iching.model.ExportFile
import com.bigbug4.iching.model.LearningBasics
import com.bigbug4.iching.model.LearningBrief
import com.bigbug4.iching.model.keyToLineValues
import com.bigbug4.iching.ui.components.MiniHexagram
import com.bigbug4.iching.ui.components.SectionCard

private val SEARCH_FIELDS = listOf(
    "all" to "全部",
    "name" to "卦名",
    "number" to "卦序",
    "key" to "二进制",
    "trigram" to "上下卦",
    "keyword" to "关键词",
)

@Composable
fun LearningScreen(vm: AppViewModel) {
    val app = LocalContext.current.applicationContext as Application
    val lvm: LearningViewModel = viewModel(
        factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                LearningViewModel(app, vm.audio) as T
        },
    )
    val boot = vm.boot

    LaunchedEffect(lvm.message) {
        val msg = lvm.message
        if (msg != null) {
            vm.message = msg
            lvm.consumeMessage()
        }
    }

    Box(modifier = Modifier.fillMaxSize()) {
        val detail = lvm.detail
        if (detail != null) {
            LearningDetailScreen(lvm = lvm, detail = detail)
        } else {
            Column(modifier = Modifier.fillMaxSize()) {
                Row(
                    modifier = Modifier.padding(start = 16.dp, end = 8.dp, top = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "易经学习",
                            style = MaterialTheme.typography.headlineMedium,
                            color = MaterialTheme.colorScheme.onBackground,
                        )
                        Text(
                            text = "文化学习参考 · 非占卜结论 · 与占卜记录相互独立",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                    if (lvm.tab == LearningTab.BASICS) {
                        IconButton(onClick = { lvm.toggleBasicsSpeech() }) {
                            Icon(
                                imageVector = if (lvm.audio.speaking) Icons.Filled.Stop else Icons.AutoMirrored.Filled.VolumeUp,
                                contentDescription = if (lvm.audio.speaking) "停止朗读" else "朗读本页",
                                tint = MaterialTheme.colorScheme.primary,
                            )
                        }
                    }
                }
                PrimaryTabRow(
                    selectedTabIndex = lvm.tab.ordinal,
                    containerColor = MaterialTheme.colorScheme.background,
                    contentColor = MaterialTheme.colorScheme.primary,
                ) {
                    LearningTab.entries.forEach { tab ->
                        Tab(
                            selected = lvm.tab == tab,
                            onClick = { lvm.selectTab(tab) },
                            text = {
                                Text(
                                    text = tab.label,
                                    style = MaterialTheme.typography.labelLarge,
                                    fontWeight = if (lvm.tab == tab) FontWeight.SemiBold else FontWeight.Normal,
                                )
                            },
                        )
                    }
                }
                Box(modifier = Modifier.weight(1f)) {
                    when (lvm.tab) {
                        LearningTab.BASICS -> BasicsTab(
                            basics = lvm.basics,
                            footer = boot?.footer ?: "娱乐与文化参考 · 非科学决策依据",
                            contentVersion = boot?.contentVersion.orEmpty(),
                        )
                        LearningTab.READER -> ReaderTab(lvm, footer = boot?.footer.orEmpty())
                        LearningTab.RELATIONS -> RelationsTab(lvm, footer = boot?.footer.orEmpty())
                        LearningTab.QUIZ -> QuizTab(lvm, footer = boot?.footer.orEmpty())
                    }
                }
            }
        }
        if (lvm.detailLoading) {
            Box(
                modifier = Modifier.fillMaxSize().clickable(enabled = false) {},
                contentAlignment = Alignment.Center,
            ) {
                CircularProgressIndicator(color = MaterialTheme.colorScheme.primary)
            }
        }
    }
}

@Composable
private fun BasicsTab(basics: LearningBasics?, footer: String, contentVersion: String) {
    if (basics == null) {
        Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            CircularProgressIndicator()
        }
        return
    }
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        basics.sections.forEach { section ->
            SectionCard(title = section.title) {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    section.paragraphs.forEach { paragraph ->
                        Text(
                            text = "• $paragraph",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                }
            }
        }
        Card(
            modifier = Modifier.fillMaxWidth(),
            colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceVariant),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
            elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
        ) {
            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = basics.disclaimer,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Text(
                    text = "内容版本 v$contentVersion · $footer",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.primary,
                )
            }
        }
        Spacer(Modifier.height(8.dp))
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ReaderTab(lvm: LearningViewModel, footer: String) {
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
                lvm.message = "已导出：${file.filename}"
            } catch (exc: Exception) {
                lvm.message = "导出失败：${exc.message ?: exc.javaClass.simpleName}"
            }
        }
        pendingExport = null
    }

    Column(modifier = Modifier.fillMaxSize()) {
        OutlinedTextField(
            value = lvm.searchQuery,
            onValueChange = lvm::updateSearch,
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 8.dp),
            singleLine = true,
            placeholder = { Text("搜索卦名 / 卦序 / key / 关键词", style = MaterialTheme.typography.bodyMedium) },
            leadingIcon = { Icon(Icons.Filled.Search, contentDescription = "搜索") },
            shape = MaterialTheme.shapes.medium,
        )
        FlowRow(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            SEARCH_FIELDS.forEach { (id, label) ->
                FilterChip(
                    selected = lvm.searchField == id,
                    onClick = { lvm.updateSearchField(id) },
                    label = { Text(label, style = MaterialTheme.typography.labelMedium) },
                    colors = FilterChipDefaults.filterChipColors(
                        selectedContainerColor = MaterialTheme.colorScheme.primary,
                        selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                    ),
                )
            }
        }
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = 16.dp, end = 8.dp, top = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "共 ${lvm.searchItems.size} / ${lvm.searchTotal} 卦",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.weight(1f),
            )
            Box {
                TextButton(onClick = { exportMenu = true }) {
                    Icon(Icons.Filled.Download, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("导出学习笔记")
                }
                DropdownMenu(expanded = exportMenu, onDismissRequest = { exportMenu = false }) {
                    DropdownMenuItem(
                        text = { Text("Markdown (.md)") },
                        onClick = {
                            exportMenu = false
                            lvm.renderExportNotes(
                                fmt = "md",
                                onReady = { file ->
                                    pendingExport = file
                                    exportLauncher.launch(file.filename)
                                },
                                onError = { lvm.message = it },
                            )
                        },
                    )
                    DropdownMenuItem(
                        text = { Text("HTML (.html)") },
                        onClick = {
                            exportMenu = false
                            lvm.renderExportNotes(
                                fmt = "html",
                                onReady = { file ->
                                    pendingExport = file
                                    exportLauncher.launch(file.filename)
                                },
                                onError = { lvm.message = it },
                            )
                        },
                    )
                }
            }
        }
        if (lvm.searchItems.isEmpty() && !lvm.loading) {
            Box(modifier = Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                Text(
                    text = "未找到匹配的卦，试试更换关键词或检索字段。",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 20.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                items(lvm.searchItems, key = { it.key }) { item ->
                    HexagramRow(item = item, onClick = { lvm.openDetail(item.key) })
                }
                item {
                    Text(
                        text = footer,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun HexagramRow(item: LearningBrief, onClick: () -> Unit) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            MiniHexagram(
                lineValues = keyToLineValues(item.key),
                modifier = Modifier.width(36.dp).height(54.dp),
                lineColor = MaterialTheme.colorScheme.onSurface,
                movingColor = MaterialTheme.colorScheme.primary,
            )
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(
                        text = "第${item.number}卦 ${item.name}",
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f),
                    )
                    if (item.bookmarked) {
                        Icon(
                            imageVector = Icons.Filled.Star,
                            contentDescription = "已加书签",
                            tint = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.size(18.dp),
                        )
                    }
                }
                Text(
                    text = "${item.upper}上${item.lower}下 · ${item.key}",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Row(verticalAlignment = Alignment.CenterVertically) {
                    if (item.keywords.isNotEmpty()) {
                        Text(
                            text = item.keywords.joinToString(" / "),
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.secondary,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f),
                        )
                    }
                    if (item.read) {
                        Text(
                            text = "已读",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}
