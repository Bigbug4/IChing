# -*- coding: utf-8 -*-
"""生成 v0.3.0 关键界面预览图（开发/文档用途）。"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ICHING_DISABLE_ANIMATION", "1")

from PySide6.QtWidgets import QApplication  # noqa: E402

from iching.services.app_service import AppService, CastRequest  # noqa: E402
from iching.services.export import ExportService  # noqa: E402
from iching.services.history import HistoryRepository  # noqa: E402
from iching.services.settings import SettingsService  # noqa: E402
from iching.ui.main_window import MainWindow  # noqa: E402
from iching.ui.theme import ensure_chinese_font  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


def main() -> None:
    app = QApplication([])
    ensure_chinese_font()
    with tempfile.TemporaryDirectory(prefix="iching_preview_") as tmp:
        root = Path(tmp)
        service = AppService()
        settings = SettingsService(root / "config.ini")
        settings.set_online_config(
            enabled=True, endpoint="https://api.example.com/v1", model="gpt-4o-mini"
        )
        win = MainWindow(
            service,
            history=HistoryRepository(root / "iching.db"),
            export_service=ExportService(root / "导出"),
            settings=settings,
        )
        win.show()
        OUT.mkdir(parents=True, exist_ok=True)
        win.switch_to(0)
        app.processEvents()
        win.grab().save(str(OUT / "12_cast_v03.png"))

        win.switch_to(4)
        app.processEvents()
        win.grab().save(str(OUT / "13_settings_online.png"))

        win.cast_page.seed_input.setText("20261225")
        win.cast_page.cast_button.click()
        app.processEvents()
        win.grab().save(str(OUT / "14_result_v03.png"))
        print("[OK] 已生成 12/13/14 预览图")
        win.close()


if __name__ == "__main__":
    main()
