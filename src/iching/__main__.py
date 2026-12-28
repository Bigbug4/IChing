# -*- coding: utf-8 -*-
"""桌面应用入口：内容包 fail-fast、首启免责、主窗口启动。"""

from __future__ import annotations

import sys
from pathlib import Path


def _handle_self_test(argv: list[str]) -> int | None:
    """打包后无界面自检：在加载 Qt 之前分流，避免 GUI 子系统输出受限。"""
    if "--self-test" not in argv:
        return None
    from .selftest import run_self_test

    report: Path | None = None
    if "--self-test-report" in argv:
        idx = argv.index("--self-test-report")
        if idx + 1 < len(argv):
            report = Path(argv[idx + 1])
    return run_self_test(report)


_SELF_TEST_EXIT = _handle_self_test(sys.argv)
if _SELF_TEST_EXIT is not None:
    raise SystemExit(_SELF_TEST_EXIT)

from PySide6.QtWidgets import QApplication, QMessageBox

from .services.app_service import AppService
from .services.export import ExportService
from .services.history import HistoryRepository
from .services.settings import SettingsService, default_config_path
from .ui.main_window import DisclaimerDialog, MainWindow
from .ui.theme import APP_FONT_FAMILY, app_icon, ensure_chinese_font


def config_path() -> Path:
    """兼容阶段 2 入口的配置路径函数。"""
    return default_config_path()


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("IChing")
    app.setStyle("Fusion")
    app.setWindowIcon(app_icon())
    ensure_chinese_font()
    font = app.font()
    font.setFamily(APP_FONT_FAMILY.split(",")[0].strip())
    app.setFont(font)

    try:
        service = AppService()
    except Exception as exc:  # noqa: BLE001 - 启动阶段需 fail-fast 并给出可读错误
        QMessageBox.critical(None, "数据加载失败", f"内容包加载失败，程序无法启动：\n{exc}")
        return 1

    settings = SettingsService()
    if not settings.is_disclaimer_accepted():
        dialog = DisclaimerDialog()
        if dialog.exec() != DisclaimerDialog.DialogCode.Accepted:
            return 0
        settings.accept_disclaimer()

    window = MainWindow(
        service,
        history=HistoryRepository(),
        export_service=ExportService(Path(settings.export_dir) if settings.export_dir else None),
        settings=settings,
    )
    if window.history.corrupt_backup:
        QMessageBox.warning(
            window, "历史库已修复",
            f"检测到历史库损坏，已备份至：\n{window.history.corrupt_backup}\n并重建空库。",
        )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
