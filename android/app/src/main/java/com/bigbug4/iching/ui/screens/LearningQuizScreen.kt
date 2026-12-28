package com.bigbug4.iching.ui.screens

import androidx.compose.foundation.BorderStroke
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
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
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
import com.bigbug4.iching.model.LearningStats
import com.bigbug4.iching.ui.components.SectionCard

private val QUIZ_LIMITS = listOf(5, 10, 20)

@Composable
fun QuizTab(lvm: LearningViewModel, footer: String) {
    var showClear by remember { mutableStateOf(false) }

    if (showClear) {
        AlertDialog(
            onDismissRequest = { showClear = false },
            title = { Text("清空学习数据") },
            text = { Text("将清空学习书签、笔记、已读进度与答题记录，不影响占卜历史与收藏。") },
            confirmButton = {
                TextButton(
                    onClick = {
                        showClear = false
                        lvm.clearLearningData()
                    },
                ) { Text("确认清空", color = MaterialTheme.colorScheme.primary) }
            },
            dismissButton = {
                TextButton(onClick = { showClear = false }) { Text("取消") }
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
        StatsCard(lvm.stats, onClear = { showClear = true })

        if (lvm.quizActive) {
            if (lvm.quizFinished) {
                FinishedCard(lvm)
            } else {
                QuestionCard(lvm)
            }
        } else {
            SetupCard(lvm)
        }

        Text(
            text = footer,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(bottom = 16.dp),
        )
    }
}

@Composable
private fun StatsCard(stats: LearningStats, onClear: () -> Unit) {
    val rate = if (stats.totalAttempts > 0) {
        "${stats.correctAttempts * 100 / stats.totalAttempts}%"
    } else {
        "—"
    }
    SectionCard(title = "学习进度", subtitle = "数据仅保存在本机学习库") {
        Text(
            text = "已读 ${stats.readHexagrams}/64 卦 · 书签 ${stats.bookmarks} · 笔记 ${stats.notes}",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Spacer(Modifier.height(2.dp))
        Text(
            text = "累计答题 ${stats.totalAttempts} 次（正确率 $rate）· 错题 ${stats.wrongCount} 道",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
            TextButton(onClick = onClear) { Text("清空学习数据") }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SetupCard(lvm: LearningViewModel) {
    val allSelected = lvm.quizKinds.isNotEmpty() && lvm.selectedKinds.size == lvm.quizKinds.size
    SectionCard(title = "选择题型与题量", subtitle = "单选题 · 题目由内容包与卦象引擎确定性生成，同内容版本可复现") {
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            FilterChip(
                selected = allSelected,
                onClick = { lvm.toggleAllKinds() },
                label = { Text("全部题型", style = MaterialTheme.typography.labelMedium) },
                colors = FilterChipDefaults.filterChipColors(
                    selectedContainerColor = MaterialTheme.colorScheme.primary,
                    selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                ),
            )
            lvm.quizKinds.forEach { kind ->
                FilterChip(
                    selected = kind.id in lvm.selectedKinds,
                    onClick = { lvm.toggleKind(kind.id) },
                    label = { Text(kind.label, style = MaterialTheme.typography.labelMedium) },
                    colors = FilterChipDefaults.filterChipColors(
                        selectedContainerColor = MaterialTheme.colorScheme.primary,
                        selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                    ),
                )
            }
        }
        Spacer(Modifier.height(8.dp))
        Text(
            text = "题量",
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(4.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            QUIZ_LIMITS.forEach { n ->
                FilterChip(
                    selected = lvm.quizLimit == n,
                    onClick = { lvm.updateQuizLimit(n) },
                    label = { Text("$n 题", style = MaterialTheme.typography.labelMedium) },
                    colors = FilterChipDefaults.filterChipColors(
                        selectedContainerColor = MaterialTheme.colorScheme.primary,
                        selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                    ),
                )
            }
        }
        Spacer(Modifier.height(10.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Button(
                onClick = { lvm.startQuiz() },
                enabled = !lvm.quizBusy,
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                ),
            ) {
                Text("开始练习")
            }
            OutlinedButton(
                onClick = { lvm.reviewWrong() },
                enabled = !lvm.quizBusy,
            ) {
                Text("错题回顾（${lvm.stats.wrongCount}）")
            }
        }
        if (lvm.quizBusy) {
            Spacer(Modifier.height(10.dp))
            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
        }
    }
}

@Composable
private fun QuestionCard(lvm: LearningViewModel) {
    val q = lvm.currentQuestion() ?: return
    val ans = lvm.answer
    SectionCard(
        title = "${if (lvm.quizMode == "wrong") "错题回顾" else "练习"} · 第 ${lvm.quizIndex + 1} / ${lvm.questions.size} 题",
        subtitle = "${q.kindLabel} · 题号 ${q.id}",
    ) {
        Text(
            text = q.prompt,
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Spacer(Modifier.height(10.dp))
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            q.options.forEachIndexed { index, option ->
                val letter = ('A' + index).toString()
                val chosen = lvm.selectedOption == option
                val isAnswer = ans != null && ans.answer == option
                val isWrongChoice = ans != null && chosen && !ans.correct
                val container = when {
                    isAnswer -> MaterialTheme.colorScheme.secondaryContainer
                    isWrongChoice -> MaterialTheme.colorScheme.primaryContainer
                    chosen -> MaterialTheme.colorScheme.primaryContainer
                    else -> MaterialTheme.colorScheme.surfaceVariant
                }
                val border = when {
                    isAnswer -> MaterialTheme.colorScheme.secondary
                    isWrongChoice -> MaterialTheme.colorScheme.primary
                    chosen -> MaterialTheme.colorScheme.primary
                    else -> MaterialTheme.colorScheme.outlineVariant
                }
                Card(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable(enabled = ans == null) { lvm.chooseOption(option) },
                    colors = CardDefaults.cardColors(containerColor = container),
                    border = BorderStroke(1.dp, border),
                    elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 11.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = letter,
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.secondary,
                        )
                        Spacer(Modifier.width(10.dp))
                        Text(
                            text = option,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurface,
                            modifier = Modifier.weight(1f),
                        )
                        if (ans != null && isAnswer) {
                            Text(
                                text = "正确答案",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.secondary,
                            )
                        } else if (isWrongChoice) {
                            Text(
                                text = "你的选择",
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.primary,
                            )
                        }
                    }
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        if (ans == null) {
            Button(
                onClick = { lvm.submitAnswer() },
                enabled = lvm.selectedOption != null && !lvm.quizBusy,
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                ),
            ) {
                Text("提交答案")
            }
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = if (ans.correct) "✓ 回答正确" else "✗ 回答不正确",
                    style = MaterialTheme.typography.titleMedium,
                    color = if (ans.correct) MaterialTheme.colorScheme.secondary else MaterialTheme.colorScheme.primary,
                )
                Text(
                    text = "正确答案：${ans.answer}",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Text(
                    text = "解析：${ans.explanation}",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Button(
                        onClick = { lvm.nextQuestion() },
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.primary,
                            contentColor = MaterialTheme.colorScheme.onPrimary,
                        ),
                    ) {
                        Text(if (lvm.quizIndex + 1 >= lvm.questions.size) "查看结果" else "下一题")
                    }
                    OutlinedButton(onClick = { lvm.exitQuiz() }) { Text("退出练习") }
                }
            }
        }
    }
}

@Composable
private fun FinishedCard(lvm: LearningViewModel) {
    SectionCard(title = "本组练习完成", subtitle = "共 ${lvm.questions.size} 题 · ${if (lvm.quizMode == "wrong") "错题回顾" else "常规练习"}") {
        Text(
            text = "累计答题 ${lvm.stats.totalAttempts} 次 · 错题 ${lvm.stats.wrongCount} 道",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
        Spacer(Modifier.height(10.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Button(
                onClick = {
                    lvm.exitQuiz()
                    lvm.startQuiz()
                },
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                ),
            ) {
                Text("再来一组")
            }
            OutlinedButton(onClick = { lvm.exitQuiz() }) { Text("返回设置") }
        }
    }
}
