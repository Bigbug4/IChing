# -*- coding: utf-8 -*-
"""配置服务集成测试：持久化与 QSettings IniFormat 兼容。"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings

from iching.services.settings import SettingsService


def test_settings_persistence(tmp_path: Path) -> None:
    path = tmp_path / "IChing" / "config.ini"
    s = SettingsService(path)
    assert s.default_method == "coins3"
    assert s.default_rule == "zhuxi"
    assert s.default_category == "general"
    assert s.is_disclaimer_accepted() is False

    s.accept_disclaimer()
    s.set_casting_defaults("random_bits", "nanjinhui", "love")
    s.set_export_dir(str(tmp_path / "导出"))

    again = SettingsService(path)
    assert again.is_disclaimer_accepted() is True
    assert again.default_method == "random_bits"
    assert again.default_rule == "nanjinhui"
    assert again.default_category == "love"
    assert again.export_dir == str(tmp_path / "导出")


def test_compatible_with_qsettings_ini(tmp_path: Path) -> None:
    path = tmp_path / "config.ini"
    q = QSettings(str(path), QSettings.Format.IniFormat)
    q.setValue("disclaimer/accepted_v1", True)
    q.sync()
    assert SettingsService(path).is_disclaimer_accepted() is True

    path2 = tmp_path / "config2.ini"
    SettingsService(path2).accept_disclaimer()
    q2 = QSettings(str(path2), QSettings.Format.IniFormat)
    assert q2.value("disclaimer/accepted_v1", False, type=bool) is True
