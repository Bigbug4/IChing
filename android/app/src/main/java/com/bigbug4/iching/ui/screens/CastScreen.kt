package com.bigbug4.iching.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.bigbug4.iching.AppViewModel
import com.bigbug4.iching.ui.components.ChipRow
import com.bigbug4.iching.ui.components.SectionCard

@Composable
fun CastScreen(vm: AppViewModel) {
    val boot = vm.boot ?: return
    val settings = boot.settings

    var question by rememberSaveable { mutableStateOf("") }
    var category by rememberSaveable(settings.defaultCategory) { mutableStateOf(settings.defaultCategory) }
    var method by rememberSaveable(settings.defaultMethod) { mutableStateOf(settings.defaultMethod) }
    var rule by rememberSaveable(settings.defaultRule) { mutableStateOf(settings.defaultRule) }
    var seed by rememberSaveable { mutableStateOf("") }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                modifier = Modifier
                    .width(52.dp)
                    .height(52.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = "易",
                    fontSize = 34.sp,
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary,
                )
            }
            Spacer(Modifier.width(10.dp))
            Column {
                Text(
                    text = "卦象推演",
                    style = MaterialTheme.typography.headlineMedium,
                    color = MaterialTheme.colorScheme.onBackground,
                )
                Text(
                    text = "静心设问 · 观象玩辞 · 反身修德",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }

        SectionCard(title = "一、关注问题", subtitle = "可留空；最多 200 字，仅保存在本机") {
            OutlinedTextField(
                value = question,
                onValueChange = { if (it.length <= 200) question = it },
                modifier = Modifier.fillMaxWidth(),
                placeholder = { Text("例如：近期项目推进应注意什么？") },
                minLines = 2,
                maxLines = 4,
                supportingText = { Text("${question.length} / 200") },
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = "关注领域",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(6.dp))
            ChipRow(options = boot.categories, selectedId = category, onSelect = { category = it })
        }

        SectionCard(title = "二、推演方式") {
            ChipRow(options = boot.methods, selectedId = method, onSelect = { method = it })
            Spacer(Modifier.height(6.dp))
            Text(
                text = if (method == "coins3") {
                    "三枚铜钱法（传统）：每爻掷三枚，字=2、背=3，自初爻而上得 6/7/8/9 并自动处理动爻。"
                } else {
                    "简易随机：每爻直接随机阴阳，无动爻，属于快捷方式而非传统法。"
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        SectionCard(title = "三、解读规则", subtitle = "决定动爻取用哪条经文，可在结果页查看追溯") {
            ChipRow(options = boot.rules, selectedId = rule, onSelect = { rule = it })
            Spacer(Modifier.height(4.dp))
            Text(
                text = if (rule == "zhuxi") {
                    "朱熹《易学启蒙》变爻取用：0 动取本卦卦辞；1 动取动爻；2 动以上爻为主；3 动取本与之卦卦辞；4 动取之卦二静爻（下为主）；5 动取之卦静爻；6 动乾用九、坤用六，余取之卦卦辞。"
                } else {
                    "南怀瑾说（备选）：按南师讲解整理，具体取用以结果页「取用依据」与规则出处为准。"
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        SectionCard(title = "四、复现与动画（可选）") {
            OutlinedTextField(
                value = seed,
                onValueChange = { input -> seed = input.filter { it.isDigit() }.take(9) },
                modifier = Modifier.fillMaxWidth(),
                label = { Text("复现 seed（非负整数）") },
                placeholder = { Text("留空使用系统真随机") },
                singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                supportingText = { Text("填写相同 seed 可完全复现卦象，便于测试与复盘") },
            )
            Spacer(Modifier.height(4.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("推演动画", style = MaterialTheme.typography.bodyLarge)
                    Text(
                        "约 11 秒三钱翻转与逐爻成象，终帧停留等待确认；可随时跳过",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                Switch(
                    checked = vm.animationEnabled,
                    onCheckedChange = { vm.updateAnimationEnabled(it) },
                )
            }
        }

        if (vm.castError != null) {
            Text(
                text = vm.castError ?: "",
                color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodyMedium,
                modifier = Modifier.padding(horizontal = 4.dp),
            )
        }

        Button(
            onClick = { vm.cast(question.trim(), category, method, rule, seed.trim()) },
            enabled = !vm.casting,
            modifier = Modifier.fillMaxWidth().height(52.dp),
            colors = ButtonDefaults.buttonColors(
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = MaterialTheme.colorScheme.onPrimary,
            ),
        ) {
            if (vm.casting) {
                CircularProgressIndicator(
                    modifier = Modifier.height(20.dp),
                    color = MaterialTheme.colorScheme.onPrimary,
                    strokeWidth = 2.dp,
                )
                Spacer(Modifier.width(10.dp))
                Text("推演中…", style = MaterialTheme.typography.titleMedium)
            } else {
                Text("开始推演", style = MaterialTheme.typography.titleMedium)
            }
        }
        Text(
            text = boot.footer,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp),
            textAlign = androidx.compose.ui.text.style.TextAlign.Center,
        )
    }
}
