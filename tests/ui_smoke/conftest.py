# -*- coding: utf-8 -*-
"""GUI 冒烟测试环境：强制 Qt offscreen 平台，不依赖显示设备。"""

import os

import pytest

from iching.services.app_service import AppService

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# GUI 冒烟测试禁用起卦动画，保证快速与确定性；动画本身由 test_animation.py 单独验证。
os.environ.setdefault("ICHING_DISABLE_ANIMATION", "1")


@pytest.fixture()
def service() -> AppService:
    return AppService()
