# 第三方组件与许可清单

本软件支持离线运行，所依赖的第三方组件如下（以实际打包产物为准）：

| 组件 | 版本范围 | 用途 | 许可 |
|---|---|---|---|
| Python | 3.10+（开发 3.13） | 运行时 | PSF License Agreement |
| PySide6 | >=6.6,<7 | Qt 6 GUI 绑定 | LGPL-3.0 / GPL-3.0（Qt for Python 官方许可） |
| PyInstaller | >=6.3（仅构建期） | 打包为 Windows one-dir 可执行文件 | GPL-2.0/GPL-3.0 及 bootloader 例外条款 |
| pytest / pytest-qt | 开发测试期 | 单元测试与 GUI 冒烟 | MIT / MIT |

**说明**
- 本软件不随包分发 Microsoft YaHei 等系统字体；启动时仅加载 Windows 自带字体用于中文显示，字体版权归 Microsoft 所有。
- 应用图标 `src/iching/ui/resources/iching.ico` 为本项目的原创程序化作品，由 `tools/make_icon.py` 仅用 Python 标准库生成，可随本项目自由使用；未使用第三方图标素材。
- 在线增强（阶段 7）仅使用 Python 标准库 `urllib.request` 与 Windows 系统凭据 API（`advapi32`/`crypt32`），不引入 `httpx` / `keyring` 等第三方运行时依赖。
- 未经核对的两份 PDF 数理/方位模型未纳入产品，见 `docs/资产归档清单.md`。
- 《易经》经文与白话内容源于工作区自带资料，出处与差异见 `docs/content-diff.md`、`docs/资产归档清单.md`；通俗解读为现代参考，不冒充经文原义。

Qt 与 PySide6 的许可文本可查阅官方站点：https://www.qt.io/licensing/ ；PyInstaller 许可：https://pyinstaller.org/en/stable/license.html
