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
from ..services.learning import (
    BASIC_SECTIONS,
    LEARNING_DISCLAIMER,
    LearningService,
    LearningStore,
    LearningStoreError,
)
from ..services.quiz_generator import QUESTION_KINDS, Question
from ..services.settings import SettingsService
from ..services.snapshot import reading_to_snapshot, snapshot_to_reading
from ..services.speech_script import (
    speech_preview_script,
    speech_script_for_basics,
    speech_script_for_learning_detail,
    speech_script_for_reading,
)

BRIDGE_VERSION = "0.4.0"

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
        self.learning: LearningService | None = None
        self.questions: tuple[Question, ...] | None = None
        self.data_dir: Path | None = None
        self.config_dir: Path | None = None

    def require(self) -> tuple[AppService, HistoryRepository, SettingsService]:
        if self.service is None or self.history is None or self.settings is None:
            raise BridgeError("not_initialized", "桥接尚未初始化，请先调用 bootstrap")
        return self.service, self.history, self.settings

    def require_learning(self) -> LearningService:
        if self.learning is None:
            raise BridgeError("not_initialized", "桥接尚未初始化，请先调用 bootstrap")
        return self.learning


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
        "sound_enabled": settings.sound_enabled,
        "sfx_volume": settings.sfx_volume,
        "speech_rate": settings.speech_rate,
        "speech_voice": settings.speech_voice,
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
    # 学习库与占卜历史库物理分离，绝不写入 history 表
    learning = LearningService(
        service.bundle.catalog,
        store=LearningStore(db_path=data_dir / "learning.db"),
        content_version=service.content_version,
    )

    _ctx.service = service
    _ctx.history = history
    _ctx.settings = settings
    _ctx.learning = learning
    _ctx.questions = None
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


@_method("history_clear")
def _history_clear(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    _, history, _ = _ctx.require()
    return {"deleted": history.clear_all()}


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
    if any(k in payload for k in ("sound_enabled", "sfx_volume", "speech_rate", "speech_voice")):
        sound_raw = payload.get("sound_enabled")
        sound: bool | None = None
        if sound_raw is not None:
            if isinstance(sound_raw, bool):
                sound = sound_raw
            elif str(sound_raw).strip().lower() in ("true", "1", "yes"):
                sound = True
            elif str(sound_raw).strip().lower() in ("false", "0", "no"):
                sound = False
            else:
                raise BridgeError("invalid_argument", "sound_enabled 必须为布尔值")
        try:
            settings.set_audio_config(
                sound_enabled=sound,
                sfx_volume=payload.get("sfx_volume"),
                speech_rate=payload.get("speech_rate"),
                speech_voice=payload.get("speech_voice"),
            )
        except (TypeError, ValueError) as exc:
            raise BridgeError("invalid_argument", f"音频配置无效: {exc}") from exc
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
# 音频朗读稿（只读文本；播放由各平台音频层负责）
# --------------------------------------------------------------------------- #

@_method("speech_reading")
def _speech_reading(payload: dict[str, Any]) -> dict[str, Any]:
    service, history, _ = _ctx.require()
    record_id = payload.get("id")
    if record_id:
        reading = history.get_reading(str(record_id))
        if reading is None:
            raise BridgeError("not_found", "历史记录不存在")
    elif "reading" in payload:
        try:
            reading = snapshot_to_reading(payload["reading"])
        except (KeyError, TypeError, ValueError) as exc:
            raise BridgeError("invalid_argument", f"Reading 快照无效: {exc}") from exc
    else:
        raise BridgeError("invalid_argument", "speech_reading 需要 id 或 reading 快照")
    category = payload.get("category")
    analysis = service.with_category(reading, str(category)).analysis if category else None
    return speech_script_for_reading(reading, analysis)


@_method("speech_learning_detail")
def _speech_learning_detail(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    key = str(payload.get("key") or "").strip()
    if not key:
        raise BridgeError("invalid_argument", "speech_learning_detail 需要 key")
    return speech_script_for_learning_detail(learning.detail(key, mark_read=False))


@_method("speech_basics")
def _speech_basics(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    _ctx.require_learning()
    return speech_script_for_basics()


@_method("speech_preview")
def _speech_preview(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    _ctx.require()
    return speech_preview_script()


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


# --------------------------------------------------------------------------- #
# 学习模块（与占卜正交：只读内容包与独立学习库，不写历史、不调用起卦/规则）
# --------------------------------------------------------------------------- #


def _hex_full(h: Any) -> dict[str, Any]:
    return {
        "number": h.number,
        "key": h.key,
        "name": h.name,
        "short_name": h.short_name,
        "upper": h.upper,
        "lower": h.lower,
        "judgment": h.judgment,
        "lines": list(h.lines),
        "use": h.use,
        "translation": h.translation,
        "xiang": h.xiang,
        "keywords": list(h.keywords),
        "insight": h.insight,
        "source": dict(h.source),
    }


def _hex_brief(h: Any, *, bookmarked: bool = False, read: bool = False) -> dict[str, Any]:
    return {
        "key": h.key,
        "number": h.number,
        "name": h.name,
        "short_name": h.short_name,
        "upper": h.upper,
        "lower": h.lower,
        "keywords": list(h.keywords),
        "bookmarked": bookmarked,
        "read": read,
    }


def _note_dict(note: Any) -> dict[str, Any]:
    return {
        "id": note.id,
        "hex_key": note.hex_key,
        "text": note.text,
        "created_at": note.created_at,
        "updated_at": note.updated_at,
    }


def _question_dict(q: Question) -> dict[str, Any]:
    # 题面不提前下发答案与解析，提交后由 learning_answer 返回
    return {
        "id": q.id,
        "kind": q.kind,
        "kind_label": q.kind_label,
        "prompt": q.prompt,
        "options": list(q.options),
        "hex_key": q.hex_key,
    }


def _stats_dict(learning: LearningService) -> dict[str, Any]:
    stats = learning.stats()
    return {
        "total_attempts": stats.total_attempts,
        "correct_attempts": stats.correct_attempts,
        "unique_questions": stats.unique_questions,
        "wrong_count": len(stats.wrong_question_ids),
        "read_hexagrams": stats.read_hexagrams,
        "bookmarks": stats.bookmarks,
        "notes": stats.notes,
    }


def _all_questions(learning: LearningService) -> tuple[Question, ...]:
    cached = _ctx.questions
    if cached is None or _ctx.learning is not learning:
        cached = learning.questions()
        _ctx.questions = cached
    return cached


def _sample_questions(pool: tuple[Question, ...], limit: int) -> tuple[Question, ...]:
    """按题型轮转取样，保证一组题覆盖多种题型；同内容版本下完全可复现。"""
    by_kind: dict[str, list[Question]] = {kind: [] for kind, _ in QUESTION_KINDS}
    for q in pool:
        by_kind.setdefault(q.kind, []).append(q)
    order = [k for k, _ in QUESTION_KINDS if by_kind.get(k)]
    picked: list[Question] = []
    while len(picked) < limit and order:
        for kind in list(order):
            if not by_kind[kind]:
                order.remove(kind)
                continue
            picked.append(by_kind[kind].pop(0))
            if len(picked) >= limit:
                break
    return tuple(picked)


@_method("learning_basics")
def _learning_basics(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    return {
        "disclaimer": LEARNING_DISCLAIMER,
        "sections": [
            {"title": title, "paragraphs": list(paragraphs)} for title, paragraphs in BASIC_SECTIONS
        ],
    }


@_method("learning_search")
def _learning_search(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    query = str(payload.get("query") or "")
    field = str(payload.get("field") or "all")
    items = learning.search(query, field)
    bookmarked = set(learning.store.bookmarked_keys())
    read = set(learning.store.read_keys())
    return {
        "items": [
            _hex_brief(h, bookmarked=h.key in bookmarked, read=h.key in read) for h in items
        ],
        "total": len(learning.catalog.all),
    }


@_method("learning_detail")
def _learning_detail(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    hex_key = str(payload.get("hex_key") or "")
    if not hex_key:
        raise BridgeError("invalid_argument", "learning_detail 需要 hex_key")
    mark_read = bool(payload.get("mark_read", True))
    detail = learning.detail(hex_key, mark_read=mark_read)
    transforms = {
        role: _hex_brief(target) for role, target in detail.transforms.items()
    }
    return {
        "hexagram": _hex_full(detail.hexagram),
        "transforms": transforms,
        "bookmarked": detail.bookmarked,
        "is_read": detail.is_read,
        "read_count": detail.read_count,
        "notes": [_note_dict(n) for n in detail.notes],
        "disclaimer": LEARNING_DISCLAIMER,
    }


@_method("learning_bookmark")
def _learning_bookmark(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    hex_key = str(payload.get("hex_key") or "")
    if not hex_key:
        raise BridgeError("invalid_argument", "learning_bookmark 需要 hex_key")
    learning.catalog.by_key(hex_key)
    enabled = payload.get("enabled")
    if enabled is None:
        state = learning.toggle_bookmark(hex_key)
    else:
        state = learning.store.set_bookmark(hex_key, learning.content_version, bool(enabled))
    return {"hex_key": hex_key, "bookmarked": bool(state)}


@_method("learning_note_add")
def _learning_note_add(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    hex_key = str(payload.get("hex_key") or "")
    text = str(payload.get("text") or "")
    if not hex_key:
        raise BridgeError("invalid_argument", "learning_note_add 需要 hex_key")
    try:
        note = learning.add_note(hex_key, text)
    except LearningStoreError as exc:
        raise BridgeError("invalid_request", str(exc)) from exc
    return {"note": _note_dict(note)}


@_method("learning_note_delete")
def _learning_note_delete(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    raw = payload.get("note_id")
    if raw is None:
        raise BridgeError("invalid_argument", "learning_note_delete 需要 note_id")
    try:
        note_id = int(raw)
    except (TypeError, ValueError) as exc:
        raise BridgeError("invalid_argument", "note_id 必须为整数") from exc
    return {"deleted": learning.delete_note(note_id)}


@_method("learning_relations")
def _learning_relations(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    stats = learning.relation_stats()
    stats_payload = {
        "total": stats.total,
        "cuo_pairs": stats.cuo_pairs,
        "zong_pairs": stats.zong_pairs,
        "self_zong": [
            _hex_brief(learning.catalog.by_key(k)) for k in stats.self_zong_keys
        ],
    }
    hex_key = str(payload.get("hex_key") or "")
    if not hex_key:
        return {"relations": None, "stats": stats_payload}
    targets = learning.relations_for(hex_key)
    current = learning.catalog.by_key(hex_key)
    return {
        "current": _hex_brief(current),
        "relations": {role: _hex_brief(target) for role, target in targets.items()},
        "stats": stats_payload,
    }


@_method("learning_quiz")
def _learning_quiz(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    kinds = payload.get("kinds")
    if kinds is not None and not isinstance(kinds, list):
        raise BridgeError("invalid_argument", "kinds 必须为数组")
    all_questions = _all_questions(learning)
    selected = [str(k) for k in kinds] if kinds else None
    if selected:
        known = {k for k, _ in QUESTION_KINDS}
        unknown = [k for k in selected if k not in known]
        if unknown:
            raise BridgeError("invalid_argument", f"未知题型: {unknown}")
        pool = tuple(q for q in all_questions if q.kind in set(selected))
    else:
        pool = all_questions
    limit = payload.get("limit")
    if limit is not None:
        try:
            limit_int = max(1, min(100, int(limit)))
        except (TypeError, ValueError) as exc:
            raise BridgeError("invalid_argument", "limit 必须为整数") from exc
        pool = _sample_questions(pool, limit_int)
    return {
        "questions": [_question_dict(q) for q in pool],
        "answering_kinds": [{"id": k, "label": label} for k, label in QUESTION_KINDS],
    }


@_method("learning_quiz_kinds")
def _learning_quiz_kinds(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    _ctx.require_learning()
    return {"kinds": [{"id": k, "label": label} for k, label in QUESTION_KINDS]}


@_method("learning_answer")
def _learning_answer(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    question_id = str(payload.get("question_id") or "")
    chosen = str(payload.get("chosen") or "")
    if not question_id:
        raise BridgeError("invalid_argument", "learning_answer 需要 question_id")
    question = next((q for q in _all_questions(learning) if q.id == question_id), None)
    if question is None:
        raise BridgeError("not_found", "题目不存在或内容版本已变更")
    result = learning.submit_answer(question, chosen)
    return {
        "correct": result.correct,
        "answer": result.answer,
        "explanation": result.explanation,
        "stats": _stats_dict(learning),
    }


@_method("learning_wrong")
def _learning_wrong(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    learning = _ctx.require_learning()
    return {"questions": [_question_dict(q) for q in learning.wrong_questions()]}


@_method("learning_stats")
def _learning_stats(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    learning = _ctx.require_learning()
    return _stats_dict(learning)


@_method("learning_export")
def _learning_export(payload: dict[str, Any]) -> dict[str, Any]:
    learning = _ctx.require_learning()
    fmt = str(payload.get("fmt") or "md").lower()
    if fmt not in ("md", "html"):
        raise BridgeError("invalid_argument", f"不支持的学习笔记格式: {fmt}")
    content = learning.render_notes(fmt)
    from datetime import datetime

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = sanitize_filename(f"iching_learning_notes_{stamp}.{fmt}")
    mime = {"md": "text/markdown", "html": "text/html"}[fmt]
    return {"filename": name, "mime": mime, "content": content}


@_method("learning_clear")
def _learning_clear(payload: dict[str, Any]) -> dict[str, Any]:
    del payload
    learning = _ctx.require_learning()
    learning.store.clear_all()
    return {"cleared": True}


# --------------------------------------------------------------------------- #
# 在线增强（默认关闭；密钥由 Android Keystore 保管，仅在内存中传入本次请求）
# --------------------------------------------------------------------------- #


class _EphemeralKeyBackend:
    """把 Kotlin 内存中解密出的密钥提供给 OnlineEnhancer；绝不落盘。"""

    name = "android_keystore"

    def __init__(self, secret: str) -> None:
        self._secret = secret

    def read(self, target: str) -> str | None:  # noqa: ARG002 - 协议需要 target 参数
        return self._secret or None

    def write(self, target: str, secret: str) -> None:  # noqa: ARG002
        raise RuntimeError("移动端在线密钥只能由 Android Keystore 保存")

    def delete(self, target: str) -> bool:  # noqa: ARG002
        return False


def _online_config(payload: dict[str, Any], settings: SettingsService) -> Any:
    from ..services.online import OnlineConfig

    timeout = payload.get("total_timeout")
    try:
        timeout_value = float(timeout) if timeout is not None else float(settings.online_total_timeout)
    except (TypeError, ValueError) as exc:
        raise BridgeError("invalid_argument", "total_timeout 必须为数字") from exc
    return OnlineConfig(
        enabled=bool(payload.get("enabled", False)),
        endpoint=str(payload.get("endpoint") or settings.online_endpoint),
        model=str(payload.get("model") or settings.online_model),
        total_timeout=timeout_value,
    )


def _outcome_dict(outcome: Any) -> dict[str, Any]:
    return {
        "ok": bool(outcome.ok),
        "text": outcome.text,
        "model": outcome.model,
        "error_code": outcome.error_code,
        "error_message": outcome.error_message,
        "elapsed_ms": outcome.elapsed_ms,
        "notice": outcome.notice,
    }


@_method("online_test")
def _online_test(payload: dict[str, Any]) -> dict[str, Any]:
    from ..services.online import OnlineEnhancer
    from ..services.secrets_store import SecretStore

    _, _, settings = _ctx.require()
    config = _online_config(payload, settings)
    secrets = SecretStore(backend=_EphemeralKeyBackend(str(payload.get("api_key") or "")))
    enhancer = OnlineEnhancer(config, secrets)
    return _outcome_dict(enhancer.test_connection())


@_method("online_enhance")
def _online_enhance(payload: dict[str, Any]) -> dict[str, Any]:
    from ..services.online import OnlineEnhancer
    from ..services.secrets_store import SecretStore

    _, _, settings = _ctx.require()
    snapshot = payload.get("reading")
    if not isinstance(snapshot, dict):
        raise BridgeError("invalid_argument", "online_enhance 需要 reading 快照")
    reading = snapshot_to_reading(snapshot)
    config = _online_config(payload, settings)
    secrets = SecretStore(backend=_EphemeralKeyBackend(str(payload.get("api_key") or "")))
    enhancer = OnlineEnhancer(config, secrets)
    return _outcome_dict(enhancer.enhance(reading))
