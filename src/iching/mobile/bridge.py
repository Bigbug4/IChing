# -*- coding: utf-8 -*-
"""Android（Chaquopy）与 Kotlin 之间的 JSON 桥接层。

设计约定：
- Kotlin 只调用一个入口：``handle(method, payload_json) -> response_json``。
- 所有响应都是 ``{"ok": true, "data": ...}`` 或 ``{"ok": false, "error": {"code", "message"}}``。
- 当前模块只聚合现有服务，不复制任何业务规则；Reading 以 snapshot 结构在两端传递。
- 所有函数均为同步调用；Kotlin 侧在单线程执行器串行调用，避免 CPython 并发问题。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable

from ..services.app_service import (
    APP_VERSION,
    CATEGORY_ORDER,
    DISCLAIMER_TEXT,
    FOOTER_TEXT,
    RULE_ORDER,
    AppService,
    CastRequest,
)
from ..services.export import render_html, render_json, render_markdown, sanitize_filename
from ..services.history import HistoryRepository
from ..services.settings import SettingsService
from ..services.snapshot import reading_to_snapshot, snapshot_to_reading

BRIDGE_VERSION = "0.2.0"

_METHODS: dict[str, Callable[[dict[str, Any]], Any]] = {}

_last_error: str = ""


class BridgeError(Exception):
    """带有稳定错误码的桥接异常，供 Kotlin 侧按 code 处理。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class _Context:
    def __init__(self) -> None:
        self.service: AppService | None = None
        self.history: HistoryRepository | None = None
        self.settings: SettingsService | None = None
        self.data_dir: Path | None = None
        self.config_dir: Path | None = None

    def require(self) -> tuple[AppService, HistoryRepository, SettingsService]:
        if self.service is None or self.history is None or self.settings is None:
            raise BridgeError("not_initialized", "桥接尚未初始化，请先调用 bootstrap")
        return self.service, self.history, self.settings


_ctx = _Context()


def _method(name: str) -> Callable[[Callable[[dict[str, Any]], Any]], Callable[[dict[str, Any]], Any]]:
    def decorator(fn: Callable[[dict[str, Any]], Any]) -> Callable[[dict[str, Any]], Any]:
        _METHODS[name] = fn
        return fn

    return decorator


def _ok(data: Any) -> dict[str, Any]:
    return {"ok": True, "data": data}


def _err(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message}}


def _panic(msg: str) -> str:
    global _last_error
    _last_error = msg
    return msg


def handle(method: str, payload_json: str | None = None) -> str:
    """统一入口：返回 JSON 字符串，绝不向 Kotlin 抛异常。"""
    try:
        fn = _METHODS.get(method)
        if fn is None:
            return json.dumps(_err("unknown_method", f"未知桥接方法: {method}"), ensure_ascii=False)
        if payload_json is None or payload_json.strip() == "":
            payload: dict[str, Any] = {}
        else:
            try:
                parsed = json.loads(payload_json)
            except json.JSONDecodeError as exc:
                return json.dumps(_err("invalid_json", f"参数不是合法 JSON: {exc}"), ensure_ascii=False)
            if not isinstance(parsed, dict):
                return json.dumps(_err("invalid_json", "参数必须是 JSON 对象"), ensure_ascii=False)
            payload = parsed
        result = fn(payload)
        return json.dumps(_ok(result), ensure_ascii=False, separators=(",", ":"))
    except BridgeError as exc:
        return json.dumps(_err(exc.code, exc.message), ensure_ascii=False)
    except ValueError as exc:
        return json.dumps(_err("invalid_request", str(exc)), ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001 - 桥接边界必须兜底，避免应用崩溃
        return json.dumps(_err("internal_error", f"{type(exc).__name__}: {exc}"), ensure_ascii=False)


def last_error() -> str:
    return _last_error


# --------------------------------------------------------------------------- #
# bootstrap
# --------------------------------------------------------------------------- #

def _settings_payload(settings: SettingsService) -> dict[str, Any]:
    return {
        "disclaimer_accepted": settings.is_disclaimer_accepted(),
        "default_method": settings.default_method,
        "default_rule": settings.default_rule,
        "default_category": settings.default_category,
        "online_enabled": settings.online_enabled,
        "online_endpoint": settings.online_endpoint,
        "online_model": settings.online_model,
        "online_total_timeout": settings.online_total_timeout,
    }


@_method("bootstrap")
def _bootstrap(payload: dict[str, Any]) -> dict[str, Any]:
    data_raw = payload.get("data_dir")
    config_raw = payload.get("config_dir")
    if not data_raw or not config_raw:
        raise BridgeError("invalid_argument", "bootstrap 需要 data_dir 与 config_dir")
    data_dir = Path(str(data_raw))
    config_dir = Path(str(config_raw))
    data_dir.mkdir(parents=True, exist_ok=True)
    config_dir.mkdir(parents=True, exist_ok=True)

    # 服务内部默认路径也使用相同根目录，避免后续新增服务误写到桌面路径
    os.environ["ICHING_DATA_DIR"] = str(data_dir)
    os.environ["ICHING_CONFIG_DIR"] = str(config_dir)

    service = AppService()
    history = HistoryRepository(db_path=data_dir / "iching.db")
    settings = SettingsService(path=config_dir / "config.ini")

    _ctx.service = service
    _ctx.history = history
    _ctx.settings = settings
    _ctx.data_dir = data_dir
    _ctx.config_dir = config_dir

    from ..core.casting import DEFAULT_METHODS

    return {
        "bridge_version": BRIDGE_VERSION,
        "app_version": APP_VERSION,
        "content_version": service.content_version,
        "hexagram_count": len(service.bundle.catalog.all),
        "disclaimer": service.general_disclaimer or DISCLAIMER_TEXT,
        "footer": FOOTER_TEXT,
        "categories": [{"id": k, "label": v} for k, v in CATEGORY_ORDER],
        "rules": [{"id": k, "label": v} for k, v in RULE_ORDER],
        "methods": [{"id": k, "label": m.display_name} for k, m in DEFAULT_METHODS.items()],
        "settings": _settings_payload(settings),
        "history_count": len(history.list(limit=100000)),
        "corrupt_backup": str(history.corrupt_backup) if history.corrupt_backup else None,
    }


# --------------------------------------------------------------------------- #
# 起卦 / 解卦
# --------------------------------------------------------------------------- #

@_method("cast")
def _cast(payload: dict[str, Any]) -> dict[str, Any]:
    service, _, settings = _ctx.require()
    request = CastRequest(
        question=str(payload.get("question") or ""),
        category=str(payload.get("category") or settings.default_category),
        method=str(payload.get("method") or settings.default_method),
        rule_profile_id=str(payload.get("rule_profile_id") or settings.default_rule),
        seed_text=str(payload.get("seed_text") or ""),
    )
    reading = service.cast(request)
    snapshot = reading_to_snapshot(reading)
    return {
        "reading": snapshot,
        "record_state": {"id": None, "favorite": False},
    }


@_method("render_export")
def _render_export(payload: dict[str, Any]) -> dict[str, Any]:
    snapshot = payload.get("reading")
    fmt = str(payload.get("fmt") or "md").lower()
    if not isinstance(snapshot, dict):
        raise BridgeError("invalid_argument", "render_export 需要 reading 快照")
    if fmt not in ("md", "html", "json"):
        raise BridgeError("invalid_argument", f"不支持的导出格式: {fmt}")
    reading = snapshot_to_reading(snapshot)
    content = {"md": render_markdown, "html": render_html, "json": render_json}[fmt](reading)
    name = sanitize_filename(str(payload.get("filename") or "")) if payload.get("filename") else ""
    if not name:
        from datetime import datetime

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = f"iching_{stamp}_{sanitize_filename(reading.primary.name)}"
    if not name.lower().endswith("." + fmt):
        name = f"{name}.{fmt}"
    mime = {"md": "text/markdown", "html": "text/html", "json": "application/json"}[fmt]
    return {"filename": name, "mime": mime, "content": content}


# --------------------------------------------------------------------------- #
# 历史 / 收藏
# --------------------------------------------------------------------------- #

@_method("history_list")
def _history_list(payload: dict[str, Any]) -> dict[str, Any]:
    _, history, _ = _ctx.require()
    summaries = history.list(
        search=payload.get("search") or None,
        category=payload.get("category") or None,
        favorite_only=bool(payload.get("favorite_only")),
        limit=int(payload.get("limit") or 500),
    )
    return {
        "items": [
            {
                "id": s.id,
                "created_at": s.created_at,
                "question": s.question,
                "category": s.category,
                "primary_key": s.primary_key,
                "primary_name": s.primary_name,
                "changed_name": s.changed_name,
                "moving_csv": s.moving_csv,
                "favorite": s.favorite,
                "favorited_at": s.favorited_at,
            }
            for s in summaries
        ]
    }


@_method("history_save")
def _history_save(payload: dict[str, Any]) -> dict[str, Any]:
    _, history, _ = _ctx.require()
    snapshot = payload.get("reading")
    if not isinstance(snapshot, dict):
        raise BridgeError("invalid_argument", "history_save 需要 reading 快照")
    reading = snapshot_to_reading(snapshot)
    record_id = history.save(reading, app_version=APP_VERSION)
    return {"id": record_id}


@_method("history_get")
def _history_get(payload: dict[str, Any]) -> dict[str, Any]:
    _, history, _ = _ctx.require()
    record_id = str(payload.get("id") or "")
    if not record_id:
        raise BridgeError("invalid_argument", "history_get 需要 id")
    reading = history.get_reading(record_id)
    if reading is None:
        raise BridgeError("not_found", "历史记录不存在")
    return {"id": record_id, "reading": reading_to_snapshot(reading)}


@_method("history_favorite")
def _history_favorite(payload: dict[str, Any]) -> dict[str, Any]:
    _, history, _ = _ctx.require()
    record_id = str(payload.get("id") or "")
    if not record_id:
        raise BridgeError("invalid_argument", "history_favorite 需要 id")
    state = history.toggle_favorite(record_id, payload.get("favorite"))
    return {"id": record_id, "favorite": bool(state)}


@_method("history_delete")
def _history_delete(payload: dict[str, Any]) -> dict[str, Any]:
    _, history, _ = _ctx.require()
    record_id = str(payload.get("id") or "")
    if not record_id:
        raise BridgeError("invalid_argument", "history_delete 需要 id")
    return {"deleted": history.delete(record_id)}


# --------------------------------------------------------------------------- #
# 设置与免责
# --------------------------------------------------------------------------- #

@_method("settings_get")
def _settings_get(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    _, _, settings = _ctx.require()
    return _settings_payload(settings)


@_method("settings_set")
def _settings_set(payload: dict[str, Any]) -> dict[str, Any]:
    _, _, settings = _ctx.require()
    method = payload.get("default_method", settings.default_method)
    rule = payload.get("default_rule", settings.default_rule)
    category = payload.get("default_category", settings.default_category)
    if payload.get("default_method") or payload.get("default_rule") or payload.get("default_category"):
        settings.set_casting_defaults(str(method), str(rule), str(category))
    if any(k in payload for k in ("online_enabled", "online_endpoint", "online_model", "online_total_timeout")):
        settings.set_online_config(
            enabled=bool(payload.get("online_enabled", settings.online_enabled)),
            endpoint=str(payload.get("online_endpoint", settings.online_endpoint)),
            model=str(payload.get("online_model", settings.online_model)),
            total_timeout=float(payload.get("online_total_timeout", settings.online_total_timeout)),
        )
    return _settings_payload(settings)


@_method("accept_disclaimer")
def _accept_disclaimer(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    _, _, settings = _ctx.require()
    settings.accept_disclaimer()
    return _settings_payload(settings)


@_method("ping")
def _ping(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    return {"pong": True, "bridge_version": BRIDGE_VERSION}


# --------------------------------------------------------------------------- #
# 自检（供 Android 端首启 smoke 与测试使用）
# --------------------------------------------------------------------------- #

@_method("smoke_test")
def _smoke_test(payload: dict[str, Any]) -> dict[str, Any]:
    """在设备上验证核心引擎与内容包：种子 42 的三钱法、64 卦加载与导出。"""
    del payload
    service, _, _ = _ctx.require()
    reading = service.cast(
        CastRequest(question="自检", category="general", method="coins3", rule_profile_id="zhuxi", seed_text="42")
    )
    snapshot = reading_to_snapshot(reading)
    checks = {
        "hexagram_count": len(service.bundle.catalog.all),
        "seed42_primary": snapshot["primary"]["name"],
        "seed42_number": snapshot["primary"]["number"],
        "seed42_key": snapshot["primary"]["key"],
        "seed42_lines": snapshot["casting"]["lines"],
        "markdown_bytes": len(render_markdown(reading).encode("utf-8")),
    }
    expected = [7, 7, 7, 8, 8, 7]
    ok = (
        checks["hexagram_count"] == 64
        and checks["seed42_primary"] == "山天大畜"
        and checks["seed42_number"] == 26
        and checks["seed42_key"] == "100111"
        and checks["seed42_lines"] == expected
        and checks["markdown_bytes"] > 500
    )
    if not ok:
        raise BridgeError("smoke_failed", f"核心自检未通过: {checks}")
    return {"passed": True, "checks": checks}
