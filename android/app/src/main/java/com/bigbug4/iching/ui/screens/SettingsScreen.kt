package com.bigbug4.iching.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.bigbug4.iching.AppViewModel
import com.bigbug4.iching.BuildConfig
import com.bigbug4.iching.ui.components.ChipRow
import com.bigbug4.iching.ui.components.KeyValueRow
import com.bigbug4.iching.ui.components.SectionCard

@Composable
fun SettingsScreen(vm: AppViewModel) {
    val boot = vm.boot ?: return
    val settings = boot.settings
    var confirmClear by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(
            text = "设置",
            style = MaterialTheme.typography.headlineMedium,
            color = MaterialTheme.colorScheme.onBackground,
        )

        SectionCard(title = "默认起卦设置", subtitle = "下次进入起卦页时的默认选项") {
            Text("起卦方式", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(4.dp))
            ChipRow(
                options = boot.methods,
                selectedId = settings.defaultMethod,
                onSelect = { vm.updateDefaults(method = it) },
            )
            Spacer(Modifier.height(8.dp))
            Text("解卦规则", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(4.dp))
            ChipRow(
                options = boot.rules,
                selectedId = settings.defaultRule,
                onSelect = { vm.updateDefaults(rule = it) },
            )
            Spacer(Modifier.height(8.dp))
            Text("默认关注领域", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Spacer(Modifier.height(4.dp))
            ChipRow(
                options = boot.categories,
                selectedId = settings.defaultCategory,
                onSelect = { vm.updateDefaults(category = it) },
            )
        }

        SectionCard(title = "体验") {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("起卦动画", style = MaterialTheme.typography.bodyLarge)
                    Text(
                        "三钱翻转与逐爻成象，约 11 秒；关闭后起卦直接进入结果页",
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

        SectionCard(title = "数据管理", subtitle = "历史与设置仅保存在本机应用私有目录") {
            KeyValueRow("历史记录", "${vm.history.size} 条")
            KeyValueRow("已收藏", "${vm.favorites.size} 条")
            Spacer(Modifier.height(8.dp))
            OutlinedButton(
                onClick = { confirmClear = true },
                enabled = vm.history.isNotEmpty() || vm.favorites.isNotEmpty(),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("清空全部历史与收藏", color = MaterialTheme.colorScheme.error)
            }
        }

        SectionCard(title = "在线增强", subtitle = "默认关闭 · 离线主流程不依赖网络 · 密钥存 Android Keystore") {
            var endpoint by remember(settings.onlineEndpoint) { mutableStateOf(settings.onlineEndpoint) }
            var model by remember(settings.onlineModel) { mutableStateOf(settings.onlineModel) }
            var keyInput by remember { mutableStateOf("") }

            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("启用在线增强", style = MaterialTheme.typography.bodyLarge)
                    Text(
                        "开启后仍需在结果页手动点击「生成在线拓展」才会联网",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                Switch(
                    checked = settings.onlineEnabled,
                    onCheckedChange = { vm.setOnlineEnabled(it) },
                )
            }
            Spacer(Modifier.height(10.dp))
            OutlinedTextField(
                value = endpoint,
                onValueChange = { endpoint = it },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                label = { Text("服务端点（OpenAI 兼容）") },
                placeholder = { Text("https://api.example.com/v1") },
            )
            Spacer(Modifier.height(6.dp))
            OutlinedTextField(
                value = model,
                onValueChange = { model = it },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                label = { Text("模型名称") },
                placeholder = { Text("例如 gpt-4o-mini") },
            )
            Spacer(Modifier.height(6.dp))
            OutlinedTextField(
                value = keyInput,
                onValueChange = { keyInput = it },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true,
                label = {
                    Text(if (vm.hasOnlineKey) "API 密钥（已保存，留空表示不修改）" else "API 密钥（未保存）")
                },
                placeholder = { Text("仅加密保存在 Android Keystore") },
                visualTransformation = PasswordVisualTransformation(),
            )
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Button(
                    onClick = { vm.saveOnlineConfig(endpoint, model, keyInput) },
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary,
                    ),
                ) {
                    Text("保存配置")
                }
                OutlinedButton(
                    onClick = { vm.testOnline(endpoint, model) },
                    enabled = !vm.onlineTesting,
                ) {
                    Text(if (vm.onlineTesting) "测试中…" else "测试连接")
                }
            }
            if (vm.hasOnlineKey) {
                TextButton(onClick = { vm.clearOnlineKey() }) {
                    Text("清除已保存的密钥并关闭", color = MaterialTheme.colorScheme.error)
                }
            }
            vm.onlineTestMessage?.let { info ->
                Text(
                    text = info,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.secondary,
                )
            }
            Spacer(Modifier.height(4.dp))
            Text(
                text = "隐私说明：开启后，所问之事与本卦取用文本将发送至你配置的服务端点；未开启或未保存密钥时完全不联网。AI 生成内容仅作拓展思路，不替代离线经文与模板解读。",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        SectionCard(title = "关于") {
            KeyValueRow("应用版本", "v${BuildConfig.VERSION_NAME}（Android 首版移植）")
            KeyValueRow("核心引擎", "v${boot.appVersion}")
            KeyValueRow("内容版本", "v${boot.contentVersion}")
            KeyValueRow("卦象数量", "${boot.hexagramCount} 卦")
            KeyValueRow("桥接版本", "v${boot.bridgeVersion}")
            Spacer(Modifier.height(8.dp))
            Text(
                text = boot.disclaimer,
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.height(6.dp))
            Text(
                text = boot.footer,
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Spacer(Modifier.height(8.dp))
    }

    if (confirmClear) {
        AlertDialog(
            onDismissRequest = { confirmClear = false },
            title = { Text("清空全部历史") },
            text = { Text("将删除所有历史记录与收藏，此操作不可撤销。学习数据（后续模块）不受影响。") },
            confirmButton = {
                TextButton(onClick = {
                    confirmClear = false
                    vm.clearHistory()
                }) { Text("确认清空", color = MaterialTheme.colorScheme.error) }
            },
            dismissButton = {
                TextButton(onClick = { confirmClear = false }) { Text("取消") }
            },
        )
    }
}
