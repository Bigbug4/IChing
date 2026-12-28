# -*- coding: utf-8 -*-
"""生成起卦动画关键帧预览图（开发/文档用途，不影响运行时）。"""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("ICHING_DISABLE_ANIMATION", "1")

from PySide6.QtWidgets import QApplication  # noqa: E402

from iching.core.models import Reading  # noqa: E402
from iching.services.app_service import AppService, CastRequest  # noqa: E402
from iching.ui.theme import ensure_chinese_font  # noqa: E402
from iching.ui.widgets.casting_animation import (  # noqa: E402
    FINISH_MS, INTRO_MS, TOSS_MS, CastingAnimationDialog,
)

OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


class _Clock:
    def __init__(self, ms: int) -> None:
        self.ms = ms

    def isValid(self) -> bool:
        return True

    def start(self) -> None:
        return None

    def elapsed(self) -> int:
        return self.ms


def main() -> None:
    app = QApplication([])
    ensure_chinese_font()
    reading = AppService().cast(CastRequest(question="预览", seed_text="20261225"))
    dialog = CastingAnimationDialog(reading)
    dialog._timer.stop()
    dialog.show()
    frames = {
        "09_animation_intro.png": INTRO_MS // 2,
        "10_animation_coins.png": INTRO_MS + TOSS_MS * 2 + int(TOSS_MS * 0.72),
        "11_animation_finish.png": INTRO_MS + 6 * TOSS_MS + FINISH_MS // 2,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for name, ms in frames.items():
        dialog._clock = _Clock(ms)
        if name == "11_animation_finish.png":
            dialog._tick()
        dialog.repaint()
        path = OUT / name
        dialog.grab().save(str(path))
        print(f"[OK] {path}")
    dialog.close()


if __name__ == "__main__":
    main()
