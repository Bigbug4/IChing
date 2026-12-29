# IChing 易学助手（Windows 桌面版）

基于工作区《易经》资料构建的**离线优先** Windows 桌面应用：核心引擎与 GUI 解耦，规则声明式可追溯，内置 64 卦完整经文、白话与通俗解读。

> **免责声明**：本软件是《易经》文化学习与自我反思工具，卦象推演内容属于文化学习与娱乐参考，**不构成科学判断或决策依据**，也不构成医疗、法律、投资、心理健康等专业建议；重大决策请咨询具备资质的专业人士。

## 功能（v0.5.0）

- **原创图标与推演动画**：随包多尺寸 ICO（朱砂方印 + 宣纸太极 + 八卦爻环，由 `tools/make_icon.py` 以 stdlib 生成）；三钱翻转、逐爻成象、动爻朱砂光效约 11 秒，终帧停留等待确认（按 Enter / 点击「查看解读」进入结果，不会一闪而过），可随时 Esc 跳过或关闭，动画只呈现已算好的 Reading，不改变结果。
- **随机推演**：三枚铜钱法（字=2、背=3，6 老阴动 / 7 少阳 / 8 少阴 / 9 老阳动，自下而上）与简易随机（无动爻，非传统法）；可选非负整数 `seed` 复现结果，留空使用系统真随机源。
- **卦象变换**：本卦、之卦、错卦、综卦、互卦；六爻图与卦象小图由 QPainter 自绘，不依赖特殊 Unicode 字形。
- **解读规则**：默认朱熹《易学启蒙》变爻取用条例，可切换南怀瑾说（备选）；声明式 JSON 规则档案，覆盖 0–6 动爻全部 7 种情形，含乾「用九」、坤「用六」特例，并显示取用依据与出处。
- **定向分析**：综合 / 事业 / 情感 / 财运 / 健康 / 学业 / 决策 7 类结构化「视角 + 反思问题 + 行动提示」，确定性渲染，不伪造权威断语；健康/财运等带专项提醒。
- **历史与收藏**：SQLite 保存完整 Reading 快照，内容或规则升级不改写旧解读；支持搜索、分类/收藏筛选、收藏切换、删除与清空（二次确认）。
- **离线导出**：Markdown / 单文件 HTML / JSON，白名单字段、HTML 转义、免责声明、原子写入；导出内容不含密钥。
- **可选在线增强（阶段 7，默认关闭）**：OpenAI 兼容协议，仅用户显式开启、配置端点/模型并保存密钥后可用；连接 3s / 读取 15s / 总预算 20s、最多 1 次重试、支持取消；成功时以显著标注「AI 生成，仅供拓展思路」的独立区块追加，失败即保留离线解读；密钥存 Windows 凭据管理器（DPAPI 文件兜底），零第三方依赖，不出现在配置/数据库/导出/日志。
- **设置**：默认推演方式/规则/领域、导出目录、在线增强配置与测试连接、历史与学习数据管理、底本说明。
- **易经学习模块（阶段 6）**：独立导航入口，与卦象推演模块正交（不调用推演/规则/解读、不写历史）：
  - 基础入门：阴阳与九六、八卦、六十四卦生成、错/综/互卦概念，方位模型标注「待核」；
  - 六十四卦阅读器：按卦序/卦名/key/上下卦/关键词检索，经文、白话与通俗解读分栏并标注来源，书签、笔记、已读进度与学习笔记导出；
  - 卦象关系图谱：错/综/互卦实时计算与跳转，8 自综、28 对综、32 对错统计；
  - 练习与进度：7 类共 834 道客观题由内容包确定性派生、答案由引擎计算并断言，支持错题回顾与学习统计。
- **音频与朗读（v0.5.0 新增）**：推演动画原创音效（与双端时间轴精确对齐、可关闭）；结果页/学习详情/入门页手动朗读按钮，桌面端走 Windows SAPI5、Android 自动探测系统文字转语音引擎（支持多引擎重试）；朗读稿由 Python 统一生成。
- **首启免责**：首次运行必须确认免责声明后方可使用；学习模块另标注「文化学习参考 · 非决策建议」。

## Android 版（v0.5.0）

方案 B：Chaquopy 嵌入 CPython 3.13 + Kotlin / Jetpack Compose 原生 UI，直接复用 `src/iching` 的核心、内容包与学习/历史服务，不复制业务规则。仅面向 Android 9+（API 28+），仅分发 APK。

- 已实现：首启免责、卦象推演（三钱法/简易随机、seed 复现）、推演动画（终帧停留、可跳过、原创音效）、结果页与手动朗读、历史/收藏/设置、导出 MD/HTML/JSON（SAF）、易经学习（基础入门、64 卦阅读器与书签笔记、关系图谱、练习与错题回顾）、Android Keystore 密钥保管与可选在线增强（默认关闭，失败降级）。
- 工程目录：`android/`（Gradle 工程，`applicationId = com.bigbug4.iching`）；桥接模块 `src/iching/mobile/bridge.py`（统一 JSON 入口 `handle(method, payload_json)`，`BRIDGE_VERSION = 0.4.0`）。
- 工具链：JDK 21、Gradle 8.13、AGP 8.13.2、Kotlin 2.2.21、Chaquopy 17.2.0、compileSdk/targetSdk 36，均位于 `D:\Android`；构建机 Python 3.13 路径由 `android/local.properties` 的 `python.build` 指定（该文件不入库）。
- 构建与测试（Windows）：

```powershell
& "D:\temp\IChing\android\gradlew.bat" -p "D:\temp\IChing\android" :app:testDebugUnitTest :app:assembleDebug
# 产物：android/app/build/outputs/apk/debug/app-debug.apk

# 签名 Release（仅 arm64-v8a；签名信息在仓库外 D:\Android\keystore\keystore.properties）
& "D:\temp\IChing\android\gradlew.bat" -p "D:\temp\IChing\android" :app:assembleRelease "-Piching.abiFilters=arm64-v8a"
# 产物：android/app/build/outputs/apk/release/app-release.apk（复制到 dist-android/IChing-v0.5.0-android-arm64.apk，不入库）
python -m pytest -q   # 150 项，含移动桥接与朗读稿单测
```

- 详细阶段状态、桥接契约与模拟器实测记录见 `docs/安卓移植实施计划.md`；v0.4.0 已发布：[GitHub Release v0.4.0](https://github.com/Bigbug4/IChing/releases/tag/v0.4.0)（`IChing-v0.4.0-android-arm64.apk`）；v0.5.0 音频与朗读版：[GitHub Release v0.5.0](https://github.com/Bigbug4/IChing/releases/tag/v0.5.0)（`IChing-v0.5.0-android-arm64.apk`），详见 `docs/安卓版发布说明-v0.5.0.md`。
- 隐私：默认完全离线；仅当用户在设置中显式配置端点/模型/密钥并开启在线增强后才会联网，密钥以 Android Keystore AES/GCM 加密保存（配置仅存 `key_ref`）。

## 内容与规则来源

- 主数据源：《完整原文及白话解释.md》（64/64 卦完整，含用九用六与白话）；交叉校验 `IChing.json`（原缺第 19 卦「地泽临」及用九用六）；通俗关键词/核心启示来自《六十四卦.md》。
- 规范化内容包由 `tools/build_content.py` 从 `archive/原始资料/` 可复现生成，差异与补录依据见 `docs/content-diff.md`。
- 卦辞/爻辞以通行本为底本，可参照 [中国哲学书电子化计划·周易](https://ctext.org/book-of-changes/zhs)；三钱法、大衍筮法、朱熹变爻取用与错/综/互卦的来源链接见 `docs/设计方案与实施计划.md` §2。
- 两份 PDF 数理/方位模型口径未经核对，**未纳入**当前功能。

## 目录结构

```
src/iching/
  core/       纯 Python 领域模型、卦象推演、卦象变换、声明式规则引擎、模板与结果编排
  data/       只读内容包（64 卦 JSON、规则档案、模板 JSON）与 fail-fast 加载校验
  services/   应用服务、快照、SQLite 历史、学习库与题库、导出、配置、在线增强与凭据存储
  mobile/     Android 桥接层（JSON in/out，无 Qt/网络导入），供 Chaquopy 调用
  ui/         PySide6 主窗口、自绘导航、推演/结果/历史/收藏/设置/易经学习页、推演动画；
              resources/iching.ico（原创多尺寸应用图标）
  selftest.py 无界面自检（--self-test）
android/     Android 工程（Kotlin + Compose + Chaquopy，复用 ../../src/iching）
packaging/   iching.spec、entry.py、version_info.txt、build.py
tools/       build_content.py（内容包构建）、make_icon.py（原创 ICO 生成）、preview_animation.py（动画预览）
tests/       unit / integration / ui_smoke / e2e
docs/        设计方案与实施计划.md、安卓移植可行性与成本调研.md、资产归档清单.md、content-diff.md、screenshots/
archive/原始资料/  6 份原始资料只读取证副本（SHA-256 基线见归档清单）
```

## 源码运行与开发

要求 Python 3.10+（本机开发使用 3.13）。

```bash
python -m pip install -e ".[dev]"
python -m iching                       # 启动 GUI
QT_QPA_PLATFORM=offscreen python -m pytest -q
PYTHONPATH=src python -m iching --self-test
```

## 构建 one-dir 产物

```bash
python -m pip install "pyinstaller>=6.3"
python -X utf8 packaging/build.py
```

产物位于 `dist/IChing/`，双击 `IChing.exe` 即可运行（无需安装 Python）。构建脚本会自动运行 `--self-test`，报告写入 `dist/iching_self_test_report.json`。

- 数据目录：`%LOCALAPPDATA%\IChing\iching.db`（推演历史）、`learning.db`（书签/笔记/进度/答题，与历史库隔离）
- 配置目录：`%APPDATA%\IChing\config.ini`（首启免责确认与默认项）
- 默认导出目录：`%USERPROFILE%\Documents\IChing导出`
- 可用环境变量覆盖：`ICHING_DATA_DIR`、`ICHING_CONFIG_DIR`

可用 `python -X utf8 packaging/build.py --self-test-only` 对现有产物单独复检；端到端测试 `pytest tests/e2e` 在产物存在时自动启用。

## 版本发布与持续迭代

源码与构建脚本在本仓库维护；**打包产物（one-dir zip）通过 GitHub Releases 分发，不纳入 Git 历史**，以免仓库膨胀。

- 版本标签遵循语义化版本：`v0.3.0`、`v0.4.0`……；每个版本对应一次 `main` 分支提交与一个 Release。
- 发布前检查：`QT_QPA_PLATFORM=offscreen python -m pytest -q`（含产物 e2e）、`python -X utf8 packaging/build.py`（内含 `--self-test`），并确认 `dist/IChing/IChing.exe` 的版本信息。
- 迭代流程：`git checkout main` → 修改与测试 → 提交 → `git tag -a vX.Y.Z -m "..."` → `git push origin main --tags` → 在 GitHub 创建 Release 并上传 `IChing-vX.Y.Z-win64.zip`。
- **协作规范（人工确认门禁）**：`git push` 到远程、创建/更新 GitHub Release 与 tag、执行 `packaging/build.py` 重新打包 `dist/`，这三类动作**必须事先获得人工明确确认**；未确认时只做本地修改、本地测试与本地提交，不推送、不打包、不发版。
- 历史 dist 备份的产物与其 exe 版本信息见各 Release 说明。

## 隐私与许可

- **默认完全离线**，不发起网络请求、不上传任何问题或卦象数据；仅当用户主动开启在线增强并点击请求时，才发送本次取用文本至自建/指定的 OpenAI 兼容服务。
- 原创应用图标由 `tools/make_icon.py` 生成（stdlib，可随项目自由使用）；第三方组件许可见 `THIRD_PARTY_NOTICES.md`，原始资料出处与归档见 `docs/资产归档清单.md`。
