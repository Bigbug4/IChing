# -*- coding: utf-8 -*-
"""本地配置服务：INI 格式，与阶段 2 的 QSettings IniFormat 兼容，无 Qt 依赖。"""

from __future__ import annotations

import configparser
import os
from datetime import datetime
from pathlib import Path

def default_config_path() -> Path:
    """配置文件位置：%APPDATA%/IChing/config.ini（可用 ICHING_CONFIG_DIR 覆写）。"""
    override = os.environ.get("ICHING_CONFIG_DIR")
    base = Path(override) if override else Path(os.environ.get("APPDATA", str(Path.home())))
    return base / "IChing" / "config.ini"


class SettingsService:
    """管理默认起卦参数、导出目录与免责确认标记。"""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path) if path is not None else default_config_path()
        self._parser = configparser.ConfigParser(interpolation=None)
        self._load()

    def _load(self) -> None:
        if not self.path.is_file():
            return
        try:
            self._parser.read(self.path, encoding="utf-8")
        except (configparser.Error, UnicodeDecodeError, OSError):
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup = self.path.with_name(f"config.ini.corrupt-{stamp}")
            os.replace(self.path, backup)
            self._parser = configparser.ConfigParser(interpolation=None)

    def _get(self, section: str, key: str, fallback: str) -> str:
        return self._parser.get(section, key, fallback=fallback)

    def _set(self, section: str, key: str, value: str) -> None:
        if not self._parser.has_section(section):
            self._parser.add_section(section)
        self._parser.set(section, key, value)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as fh:
                self._parser.write(fh)
            os.replace(tmp, self.path)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            raise OSError(f"保存配置失败: {exc}") from exc

    def is_disclaimer_accepted(self) -> bool:
        return self._get("disclaimer", "accepted_v1", "false").lower() in ("true", "1", "yes")

    def accept_disclaimer(self) -> None:
        self._set("disclaimer", "accepted_v1", "true")
        self.save()

    @property
    def default_method(self) -> str:
        return self._get("casting", "method", "coins3")

    @property
    def default_rule(self) -> str:
        return self._get("casting", "rule", "zhuxi")

    @property
    def default_category(self) -> str:
        return self._get("casting", "category", "general")

    def set_casting_defaults(self, method: str, rule: str, category: str) -> None:
        self._set("casting", "method", method)
        self._set("casting", "rule", rule)
        self._set("casting", "category", category)
        self.save()

    @property
    def export_dir(self) -> str:
        return self._get("export", "directory", "")

    def set_export_dir(self, directory: str) -> None:
        self._set("export", "directory", directory)
        self.save()

    # ---- 阶段 7：在线增强配置（只保存开关/端点/模型/引用名，绝不保存密钥） ----

    @property
    def online_enabled(self) -> bool:
        return self._get("online", "enabled", "false").lower() in ("true", "1", "yes")

    @property
    def online_endpoint(self) -> str:
        return self._get("online", "endpoint", "").strip()

    @property
    def online_model(self) -> str:
        return self._get("online", "model", "").strip()

    @property
    def online_api_key_ref(self) -> str:
        return self._get("online", "key_ref", "iching_online_api_key").strip() or "iching_online_api_key"

    @property
    def online_total_timeout(self) -> float:
        raw = self._get("online", "total_timeout", "20")
        try:
            value = float(raw)
            return value if 0.1 <= value <= 120 else 20.0
        except ValueError:
            return 20.0

    def set_online_config(
        self,
        *,
        enabled: bool,
        endpoint: str,
        model: str,
        total_timeout: float = 20.0,
    ) -> None:
        self._set("online", "enabled", "true" if enabled else "false")
        self._set("online", "endpoint", endpoint.strip())
        self._set("online", "model", model.strip())
        self._set("online", "total_timeout", f"{float(total_timeout):.1f}")
        self._set("online", "key_ref", self.online_api_key_ref)
        self.save()
